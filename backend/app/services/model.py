from collections.abc import AsyncIterator
from dataclasses import dataclass, field
from typing import Any, Protocol


class ModelNotConfigured(RuntimeError):
    pass


class ModelRequestError(RuntimeError):
    pass


class ModelAuthFailed(ModelRequestError):
    pass


class ModelUnavailable(ModelRequestError):
    pass


@dataclass
class ToolCall:
    id: str
    name: str
    arguments: str


@dataclass
class ModelStreamChunk:
    content: str = ""
    usage: dict[str, int] | None = None
    tool_calls: list[ToolCall] = field(default_factory=list)


class ChatModel(Protocol):
    def stream(
        self,
        messages: list[dict[str, Any]],
        *,
        max_tokens: int,
        tools: list[dict[str, Any]] | None = None,
    ) -> AsyncIterator[ModelStreamChunk]:
        pass


class MockChatModel:
    def __init__(self) -> None:
        self.calls: list[list[dict[str, Any]]] = []
        self.max_tokens_calls: list[int] = []

    async def stream(
        self,
        messages: list[dict[str, Any]],
        *,
        max_tokens: int,
        tools: list[dict[str, Any]] | None = None,
    ) -> AsyncIterator[ModelStreamChunk]:
        del tools
        self.calls.append(list(messages))
        self.max_tokens_calls.append(max_tokens)
        yield ModelStreamChunk(content="这是")
        yield ModelStreamChunk(content="本地演示")
        yield ModelStreamChunk(
            content="回复。",
            usage={"prompt_tokens": 8, "completion_tokens": 8},
        )
