import json
import math
import uuid
from typing import Any, Protocol

from sqlalchemy import case, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import (
    Conversation,
    ConversationMemory,
    Message,
    SystemSettings,
)
from app.models.base import utcnow
from app.services.model import ModelStreamChunk
from app.services.token_quota import reserve_tokens, settle_tokens


class SummaryGateway(Protocol):
    def stream(
        self,
        messages: list[dict[str, Any]],
        *,
        max_tokens: int,
        tools: list[dict[str, Any]] | None = None,
    ):
        ...


def estimate_tokens(text: str) -> int:
    ascii_chars = sum(1 for char in text if ord(char) < 128)
    non_ascii_chars = len(text) - ascii_chars
    return max(1, math.ceil(ascii_chars / 4 + non_ascii_chars * 0.75))


def estimate_message_tokens(message: dict[str, Any]) -> int:
    content = message.get("content", "")
    if isinstance(content, str):
        return estimate_tokens(content)
    if not isinstance(content, list):
        return estimate_tokens(json.dumps(message, ensure_ascii=False))
    total = 0
    for part in content:
        if not isinstance(part, dict):
            continue
        if part.get("type") == "text" and isinstance(part.get("text"), str):
            total += estimate_tokens(part["text"])
        elif part.get("type") == "image_url":
            total += 1_000
    return max(1, total)


def estimate_messages_tokens(messages: list[dict[str, Any]]) -> int:
    return sum(estimate_message_tokens(message) for message in messages)


def build_agent_messages(
    summary: str,
    recent_messages: list[dict[str, Any]],
    current_message: dict[str, Any],
    system_prompt: str,
    max_context_tokens: int,
) -> list[dict[str, Any]]:
    system_message = {"role": "system", "content": system_prompt}
    remaining = (
        max_context_tokens
        - estimate_message_tokens(system_message)
        - estimate_message_tokens(current_message)
    )
    selected: list[dict[str, Any]] = []
    for message in reversed(recent_messages):
        cost = estimate_message_tokens(message)
        if cost > remaining:
            break
        selected.append(message)
        remaining -= cost
    selected.reverse()

    messages: list[dict[str, Any]] = [system_message]
    if summary:
        summary_message = {
            "role": "system",
            "content": f"较早对话的滚动摘要：\n{summary}",
        }
        if estimate_message_tokens(summary_message) <= remaining:
            messages.append(summary_message)
    messages.extend(selected)
    messages.append(current_message)
    return messages


async def get_or_create_memory(
    session: AsyncSession,
    conversation_id: uuid.UUID,
) -> ConversationMemory:
    memory = await session.scalar(
        select(ConversationMemory).where(
            ConversationMemory.conversation_id == conversation_id
        )
    )
    if memory is None:
        memory = ConversationMemory(conversation_id=conversation_id)
        session.add(memory)
        await session.flush()
    return memory


async def load_recent_messages(
    session: AsyncSession,
    conversation_id: uuid.UUID,
    *,
    limit: int = 200,
) -> list[Message]:
    statement = (
        select(Message)
        .where(
            Message.conversation_id == conversation_id,
            Message.status.in_(["completed", "stopped"]),
        )
        .order_by(
            Message.created_at.asc(),
            case((Message.role == "user", 0), else_=1),
            Message.id.asc(),
        )
        .limit(limit)
    )
    return list((await session.scalars(statement)).all())


def unsummarized_messages(
    messages: list[Message],
    memory: ConversationMemory,
) -> list[Message]:
    checkpoint = memory.summarized_through_message_id
    if checkpoint is None:
        return messages
    for index, message in enumerate(messages):
        if message.id == checkpoint:
            return messages[index + 1 :]
    return messages


def needs_compaction(
    messages: list[Message],
    memory: ConversationMemory,
    recent_token_budget: int,
) -> bool:
    unsummarized = unsummarized_messages(messages, memory)
    return (
        estimate_messages_tokens(
            [
                {"role": message.role, "content": message.content}
                for message in unsummarized
            ]
        )
        > recent_token_budget
    )


async def compact_conversation(
    session: AsyncSession,
    gateway: SummaryGateway,
    conversation_id: uuid.UUID,
    settings: SystemSettings,
) -> ConversationMemory:
    conversation = await session.get(Conversation, conversation_id)
    if conversation is None:
        raise LookupError("conversation not found")
    memory = await get_or_create_memory(session, conversation_id)
    all_messages = await load_recent_messages(
        session,
        conversation_id,
        limit=500,
    )
    unsummarized = unsummarized_messages(all_messages, memory)
    if not unsummarized:
        await session.commit()
        return memory

    transcript_candidates = [
        {"role": message.role, "content": message.content}
        for message in unsummarized
    ]
    recent_budget = settings.recent_token_budget or 12_000
    summary_budget = settings.summary_token_budget or 4_000
    remaining = max(recent_budget, 1_000)
    selected: list[dict[str, str]] = []
    for item in reversed(transcript_candidates):
        cost = estimate_message_tokens(item)
        if cost > remaining:
            break
        selected.append(item)
        remaining -= cost
    selected.reverse()
    transcript = "\n".join(
        f"{item['role']}：{item['content']}" for item in selected
    )
    old_summary = memory.summary or "（暂无摘要）"
    prompt_budget = max(summary_budget * 8, 4_000)
    prompt = (
        f"已有摘要：\n{old_summary}\n\n"
        f"新增对话：\n{transcript}\n\n"
        "请用简洁中文更新滚动摘要，保留用户目标、事实、决定、未完成事项和"
        "重要约束。不要添加对话中没有的信息。"
    )
    if estimate_tokens(prompt) > prompt_budget:
        prompt = prompt[: prompt_budget * 3]

    memory.last_attempt_at = utcnow()
    estimate = estimate_tokens(prompt) + summary_budget
    reserved = 0
    try:
        reserved = await reserve_tokens(
            session,
            conversation_id=conversation_id,
            estimated_tokens=estimate,
        )
        content_parts: list[str] = []
        usage: dict[str, int] | None = None
        async for chunk in gateway.stream(
            [
                {
                    "role": "system",
                    "content": "你负责压缩对话记忆，只输出更新后的摘要。",
                },
                {"role": "user", "content": prompt},
            ],
            max_tokens=summary_budget,
        ):
            if chunk.content:
                content_parts.append(chunk.content)
            if chunk.usage is not None:
                usage = chunk.usage
        summary = "".join(content_parts).strip()
        if not summary:
            raise RuntimeError("summary model returned no content")
        estimated = usage is None
        input_tokens = (
            int(usage.get("prompt_tokens", 0))
            if usage is not None
            else estimate_tokens(prompt)
        )
        output_tokens = (
            int(usage.get("completion_tokens", 0))
            if usage is not None
            else summary_budget
        )
        await settle_tokens(
            session,
            conversation_id=conversation_id,
            user_id=conversation.user_id,
            message_id=None,
            purpose="memory_summary",
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            reserved_tokens=reserved,
            estimated=estimated,
            status="completed",
        )
        memory.summary = summary
        memory.summary_tokens = estimate_tokens(summary)
        memory.summarized_through_message_id = unsummarized[-1].id
        memory.revision += 1
        memory.last_error = None
        await session.commit()
        return memory
    except Exception as exc:
        if reserved:
            await settle_tokens(
                session,
                conversation_id=conversation_id,
                user_id=conversation.user_id,
                message_id=None,
                purpose="memory_summary",
                input_tokens=estimate_tokens(prompt),
                output_tokens=summary_budget,
                reserved_tokens=reserved,
                estimated=True,
                status="failed",
            )
        memory.last_attempt_at = utcnow()
        memory.last_error = str(exc)[:500]
        await session.commit()
        raise
