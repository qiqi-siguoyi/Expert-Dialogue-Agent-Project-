from collections.abc import AsyncIterator

import pytest
from sqlalchemy import select

from app.models import (
    Conversation,
    ConversationMemory,
    Message,
    SystemSettings,
    User,
)
from app.services.memory import (
    build_agent_messages,
    compact_conversation,
    estimate_tokens,
)
from app.services.model import ModelStreamChunk


def test_recent_turns_are_kept_before_older_summary():
    summary = "旧摘要"
    recent = [
        {"role": "user", "content": "最近问题"},
        {"role": "assistant", "content": "最近回答"},
    ]
    messages = build_agent_messages(
        summary=summary,
        recent_messages=recent,
        current_message={"role": "user", "content": "当前问题"},
        system_prompt="系统",
        max_context_tokens=200,
    )

    assert messages[0] == {"role": "system", "content": "系统"}
    assert messages[-1]["content"] == "当前问题"
    assert any("最近回答" in str(item["content"]) for item in messages)
    assert estimate_tokens("你好 hello") > 0


class SummaryGateway:
    async def stream(
        self,
        messages: list[dict[str, object]],
        *,
        max_tokens: int,
        tools: list[dict[str, object]] | None = None,
    ) -> AsyncIterator[ModelStreamChunk]:
        del messages, max_tokens, tools
        yield ModelStreamChunk(
            content="用户询问了项目代号。",
            usage={"prompt_tokens": 20, "completion_tokens": 8},
        )


@pytest.mark.asyncio
async def test_compaction_persists_summary_and_checkpoint(
    isolated_sessionmaker,
):
    async with isolated_sessionmaker() as session:
        user = User(
            email="memory@example.com",
            display_name="Memory",
            password_hash="x",
        )
        conversation = Conversation(user=user, title="Memory")
        session.add(conversation)
        await session.flush()
        first = Message(
            conversation_id=conversation.id,
            role="user",
            content="项目代号是什么？",
            status="completed",
        )
        second = Message(
            conversation_id=conversation.id,
            role="assistant",
            content="项目代号是北极星。",
            status="completed",
        )
        session.add_all([first, second])
        await session.commit()
        conversation_id = conversation.id
        second_id = second.id

    async with isolated_sessionmaker() as session:
        memory = await compact_conversation(
            session,
            SummaryGateway(),
            conversation_id,
            SystemSettings(),
        )
        stored = await session.scalar(
            select(ConversationMemory).where(
                ConversationMemory.conversation_id == conversation_id
            )
        )

    assert memory.summary == "用户询问了项目代号。"
    assert memory.summarized_through_message_id == second_id
    assert stored is not None
    assert stored.revision == 1
