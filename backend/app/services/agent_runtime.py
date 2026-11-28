import json
import uuid
from collections.abc import AsyncIterator, Awaitable, Callable
from dataclasses import dataclass
from typing import Any, Protocol

from app.services.agent_registry import AgentSnapshot
from app.services.memory import estimate_messages_tokens
from app.services.model import ModelStreamChunk, ToolCall
from app.services.token_quota import TokenQuota
from app.services.tool_registry import ToolConfirmationRequired


class Gateway(Protocol):
    def stream(
        self,
        messages: list[dict[str, Any]],
        *,
        max_tokens: int,
        tools: list[dict[str, Any]] | None = None,
    ) -> AsyncIterator[ModelStreamChunk]:
        ...


class Tools(Protocol):
    async def execute(
        self,
        tool_call: ToolCall,
        *,
        snapshot: AgentSnapshot,
        conversation_id: uuid.UUID,
        user_id: uuid.UUID,
        confirmed: bool = False,
        confirmation_id: uuid.UUID | None = None,
    ) -> str:
        ...


@dataclass(frozen=True)
class RuntimeEvent:
    name: str
    data: dict[str, Any]


ConfirmationWaiter = Callable[
    [ToolConfirmationRequired],
    Awaitable[bool],
]


class AgentRuntime:
    def __init__(
        self,
        gateway: Gateway,
        tools: Tools,
        *,
        output_token_reserve: int = 4_000,
        max_rounds: int = 6,
        confirmation_waiter: ConfirmationWaiter | None = None,
    ) -> None:
        self.gateway = gateway
        self.tools = tools
        self.output_token_reserve = max(1, output_token_reserve)
        self.max_rounds = min(12, max(1, max_rounds))
        self.confirmation_waiter = confirmation_waiter

    async def stream(
        self,
        *,
        snapshot: AgentSnapshot,
        conversation_id: uuid.UUID,
        user_id: uuid.UUID,
        messages: list[dict[str, Any]],
        quota: TokenQuota,
        purpose: str = "chat",
    ) -> AsyncIterator[RuntimeEvent]:
        working = list(messages)
        schemas = snapshot.tool_schemas
        for round_index in range(self.max_rounds):
            estimated = (
                estimate_messages_tokens(working) + self.output_token_reserve
            )
            reserved = await quota.reserve(estimated_tokens=estimated)
            content_parts: list[str] = []
            tool_calls: list[ToolCall] = []
            usage: dict[str, int] | None = None
            try:
                async for chunk in self.gateway.stream(
                    working,
                    max_tokens=self.output_token_reserve,
                    tools=schemas or None,
                ):
                    if chunk.content:
                        content_parts.append(chunk.content)
                        yield RuntimeEvent(
                            "delta",
                            {"content": chunk.content},
                        )
                    if chunk.usage is not None:
                        usage = chunk.usage
                    if chunk.tool_calls:
                        tool_calls.extend(chunk.tool_calls)
            finally:
                estimated_usage = usage is None
                input_tokens = (
                    int(usage.get("prompt_tokens", 0))
                    if usage is not None
                    else estimate_messages_tokens(working)
                )
                output_tokens = (
                    int(usage.get("completion_tokens", 0))
                    if usage is not None
                    else self.output_token_reserve
                )
                await quota.settle(
                    input_tokens=input_tokens,
                    output_tokens=output_tokens,
                    reserved_tokens=reserved,
                    purpose=purpose if round_index == 0 else "tool",
                    estimated=estimated_usage,
                    status="completed",
                )

            content = "".join(content_parts)
            yield RuntimeEvent(
                "usage",
                {
                    "prompt_tokens": input_tokens,
                    "completion_tokens": output_tokens,
                    "total_tokens": input_tokens + output_tokens,
                    "estimated": estimated_usage,
                },
            )
            if not tool_calls:
                return

            assistant_entry: dict[str, Any] = {
                "role": "assistant",
                "content": content or None,
                "tool_calls": [
                    {
                        "id": call.id,
                        "type": "function",
                        "function": {
                            "name": call.name,
                            "arguments": call.arguments,
                        },
                    }
                    for call in tool_calls
                ],
            }
            working.append(assistant_entry)
            for call in tool_calls:
                yield RuntimeEvent(
                    "tool_started",
                    {"tool_name": call.name, "call_id": call.id},
                )
                try:
                    result = await self.tools.execute(
                        call,
                        snapshot=snapshot,
                        conversation_id=conversation_id,
                        user_id=user_id,
                    )
                    tool_status = "completed"
                except ToolConfirmationRequired as required:
                    yield RuntimeEvent(
                        "tool_confirmation_required",
                        {
                            "confirmation_id": str(required.confirmation_id),
                            "tool_name": required.tool_name,
                            "arguments_summary": required.arguments_summary,
                            "expires_at": required.expires_at,
                        },
                    )
                    approved = (
                        await self.confirmation_waiter(required)
                        if self.confirmation_waiter is not None
                        else False
                    )
                    if approved:
                        try:
                            result = await self.tools.execute(
                                call,
                                snapshot=snapshot,
                                conversation_id=conversation_id,
                                user_id=user_id,
                                confirmed=True,
                                confirmation_id=required.confirmation_id,
                            )
                            tool_status = "completed"
                        except Exception as exc:
                            result = f"工具执行失败：{str(exc)[:500]}"
                            tool_status = "failed"
                    else:
                        deny = getattr(self.tools, "deny", None)
                        if deny is not None:
                            await deny(required.confirmation_id)
                        result = "用户未批准该副作用工具调用。"
                        tool_status = "denied"
                except Exception as exc:
                    result = f"工具执行失败：{str(exc)[:500]}"
                    tool_status = "failed"

                result = result[:16_000]
                yield RuntimeEvent(
                    "tool_finished",
                    {
                        "tool_name": call.name,
                        "status": tool_status,
                        "result_excerpt": result[:500],
                    },
                )
                working.append(
                    {
                        "role": "tool",
                        "tool_call_id": call.id,
                        "name": call.name,
                        "content": result,
                    }
                )

        yield RuntimeEvent(
            "tool_finished",
            {
                "tool_name": "tool_loop",
                "status": "limit_reached",
                "result_excerpt": "已达到最大工具轮次。",
            },
        )
