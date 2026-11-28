import asyncio
import json
from collections.abc import AsyncIterator
from dataclasses import dataclass
from typing import Any, Protocol

import httpx

from app.core.config import Settings


class ModelNotConfigured(RuntimeError):
    pass


class ModelRequestError(RuntimeError):
    pass


@dataclass
class ModelStreamChunk:
    content: str = ""
    usage: dict[str, int] | None = None


class ChatModel(Protocol):
    def stream(
        self,
        messages: list[dict[str, Any]],
        model: str,
        *,
        temperature: float = 0.7,
    ) -> AsyncIterator[ModelStreamChunk]:
        pass


class MockChatModel:
    def __init__(self) -> None:
        self.calls: list[list[dict[str, str]]] = []

    async def stream(
        self,
        messages: list[dict[str, Any]],
        model: str,
        *,
        temperature: float = 0.7,
    ) -> AsyncIterator[ModelStreamChunk]:
        del model, temperature
        self.calls.append(list(messages))
        yield ModelStreamChunk(content="这是")
        yield ModelStreamChunk(content="本地演示")
        yield ModelStreamChunk(
            content="回复。",
            usage={"prompt_tokens": 8, "completion_tokens": 8},
        )


class DeepSeekClient:
    def __init__(
        self,
        settings: Settings,
        *,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self.settings = settings
        self.transport = transport

    async def stream(
        self,
        messages: list[dict[str, Any]],
        model: str,
        *,
        temperature: float = 0.7,
    ) -> AsyncIterator[ModelStreamChunk]:
        if not self.settings.deepseek_api_key:
            raise ModelNotConfigured("尚未配置 DeepSeek API Key")

        url = (
            self.settings.deepseek_base_url.rstrip("/")
            + "/chat/completions"
        )
        payload = {
            "model": model,
            "messages": messages,
            "temperature": temperature,
            "stream": True,
            "stream_options": {"include_usage": True},
        }
        headers = {
            "Authorization": f"Bearer {self.settings.deepseek_api_key}",
            "Accept": "text/event-stream",
            "Content-Type": "application/json",
        }
        retry_attempted = False
        yielded_content = False

        while True:
            try:
                async with httpx.AsyncClient(
                    transport=self.transport,
                    timeout=httpx.Timeout(120.0, connect=10.0),
                ) as client:
                    async with client.stream(
                        "POST",
                        url,
                        headers=headers,
                        json=payload,
                    ) as response:
                        if response.status_code >= 400:
                            if (
                                not retry_attempted
                                and not yielded_content
                                and (
                                    response.status_code == 429
                                    or response.status_code >= 500
                                )
                            ):
                                retry_attempted = True
                                await asyncio.sleep(0.5)
                                continue
                            raise ModelRequestError("模型服务暂时不可用")

                        async for line in response.aiter_lines():
                            if not line.startswith("data:"):
                                continue
                            data = line.removeprefix("data:").strip()
                            if not data or data == "[DONE]":
                                continue
                            try:
                                item = json.loads(data)
                            except json.JSONDecodeError:
                                continue
                            if not isinstance(item, dict):
                                continue

                            usage = item.get("usage")
                            parsed_usage = None
                            if isinstance(usage, dict):
                                parsed_usage = {
                                    key: value
                                    for key, value in usage.items()
                                    if isinstance(value, int)
                                }

                            content = ""
                            choices = item.get("choices")
                            if isinstance(choices, list) and choices:
                                choice = choices[0]
                                if isinstance(choice, dict):
                                    delta = choice.get("delta")
                                    if isinstance(delta, dict):
                                        value = delta.get("content")
                                        if isinstance(value, str):
                                            content = value

                            if content:
                                yielded_content = True
                            if content or parsed_usage:
                                yield ModelStreamChunk(
                                    content=content,
                                    usage=parsed_usage,
                                )

                if not yielded_content:
                    raise ModelRequestError("模型未返回有效内容")
                return
            except ModelRequestError:
                raise
            except httpx.HTTPError as exc:
                raise ModelRequestError("模型服务连接失败") from exc


def build_model_client(settings: Settings) -> ChatModel:
    if settings.deepseek_mock:
        return MockChatModel()
    return DeepSeekClient(settings)
