import asyncio
import json
from collections.abc import AsyncIterator
from dataclasses import dataclass
from typing import Any

import httpx
from cryptography.exceptions import InvalidTag
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.secrets import SecretCipher
from app.models import RuntimeModelConfig
from app.services.model import (
    ModelAuthFailed,
    ModelNotConfigured,
    ModelRequestError,
    ModelStreamChunk,
    ModelUnavailable,
    ToolCall,
)

FIXED_MODEL_NAME = "4.1flash"


def _key_hint(value: str) -> str:
    return f"****{value[-4:]}" if len(value) >= 4 else "****"


@dataclass(frozen=True)
class ModelRuntimeConfig:
    base_url: str
    api_key: str
    context_token_limit: int


async def import_legacy_model_key(
    session: AsyncSession,
    cipher: SecretCipher,
    settings: Settings,
) -> None:
    if not settings.deepseek_api_key:
        return
    config = await session.scalar(
        select(RuntimeModelConfig).where(
            RuntimeModelConfig.singleton_key == "global"
        )
    )
    if config is None:
        config = RuntimeModelConfig(
            singleton_key="global",
            base_url=settings.deepseek_base_url,
            model_name=FIXED_MODEL_NAME,
            context_token_limit=32_000,
        )
        session.add(config)
    if config.api_key_ciphertext:
        return
    config.model_name = FIXED_MODEL_NAME
    config.api_key_ciphertext = cipher.encrypt(settings.deepseek_api_key)
    config.api_key_hint = _key_hint(settings.deepseek_api_key)
    await session.commit()


async def load_runtime_model(
    session: AsyncSession,
    cipher: SecretCipher,
) -> ModelRuntimeConfig:
    config = await session.scalar(
        select(RuntimeModelConfig).where(
            RuntimeModelConfig.singleton_key == "global"
        )
    )
    if (
        config is None
        or not config.api_key_ciphertext
        or config.context_token_limit <= 0
    ):
        raise ModelNotConfigured("尚未配置运行时模型凭据")
    try:
        api_key = cipher.decrypt(config.api_key_ciphertext)
    except (InvalidTag, ValueError) as exc:
        raise ModelNotConfigured("模型凭据无法解密，请管理员重新保存") from exc
    return ModelRuntimeConfig(
        base_url=config.base_url.rstrip("/"),
        api_key=api_key,
        context_token_limit=config.context_token_limit,
    )


async def get_context_token_limit(session: AsyncSession) -> int:
    config = await session.scalar(
        select(RuntimeModelConfig).where(
            RuntimeModelConfig.singleton_key == "global"
        )
    )
    if config is None or config.context_token_limit <= 0:
        return 32_000
    return config.context_token_limit


class FixedModelGateway:
    def __init__(
        self,
        config: ModelRuntimeConfig,
        *,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self.config = config
        self.transport = transport

    async def stream(
        self,
        messages: list[dict[str, Any]],
        *,
        max_tokens: int,
        tools: list[dict[str, Any]] | None = None,
    ) -> AsyncIterator[ModelStreamChunk]:
        payload: dict[str, Any] = {
            "model": FIXED_MODEL_NAME,
            "messages": messages,
            "max_tokens": max_tokens,
            "temperature": 0.7,
            "stream": True,
            "stream_options": {"include_usage": True},
        }
        if tools:
            payload["tools"] = tools
        headers = {
            "Authorization": f"Bearer {self.config.api_key}",
            "Accept": "text/event-stream",
            "Content-Type": "application/json",
        }
        url = self.config.base_url + "/chat/completions"
        retry_attempted = False
        yielded_content = False

        while True:
            try:
                tool_buffers: dict[int, dict[str, str]] = {}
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
                        if response.status_code in {401, 403}:
                            raise ModelAuthFailed("模型服务认证失败")
                        if response.status_code == 429 or response.status_code >= 500:
                            if not retry_attempted and not yielded_content:
                                retry_attempted = True
                                await asyncio.sleep(0.5)
                                continue
                            raise ModelUnavailable("模型服务暂时不可用")
                        if response.status_code >= 400:
                            raise ModelRequestError("模型请求被拒绝")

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
                            delta_calls: list[dict[str, Any]] = []
                            choices = item.get("choices")
                            if isinstance(choices, list) and choices:
                                choice = choices[0]
                                if isinstance(choice, dict):
                                    delta = choice.get("delta")
                                    if isinstance(delta, dict):
                                        value = delta.get("content")
                                        if isinstance(value, str):
                                            content = value
                                        raw_calls = delta.get("tool_calls")
                                        if isinstance(raw_calls, list):
                                            delta_calls = [
                                                call
                                                for call in raw_calls
                                                if isinstance(call, dict)
                                            ]
                            for call in delta_calls:
                                index = call.get("index", len(tool_buffers))
                                if not isinstance(index, int):
                                    continue
                                buffer = tool_buffers.setdefault(
                                    index,
                                    {"id": "", "name": "", "arguments": ""},
                                )
                                call_id = call.get("id")
                                if isinstance(call_id, str):
                                    buffer["id"] += call_id
                                function = call.get("function")
                                if isinstance(function, dict):
                                    name = function.get("name")
                                    if isinstance(name, str):
                                        buffer["name"] += name
                                    arguments = function.get("arguments")
                                    if isinstance(arguments, str):
                                        buffer["arguments"] += arguments

                            if content:
                                yielded_content = True
                            if content or parsed_usage:
                                yield ModelStreamChunk(
                                    content=content,
                                    usage=parsed_usage,
                                )

                tool_calls = [
                    ToolCall(
                        id=buffer["id"] or f"tool-call-{index}",
                        name=buffer["name"],
                        arguments=buffer["arguments"] or "{}",
                    )
                    for index, buffer in sorted(tool_buffers.items())
                    if buffer["name"]
                ]
                if tool_calls:
                    yield ModelStreamChunk(tool_calls=tool_calls)
                if not yielded_content and not tool_calls:
                    raise ModelRequestError("模型未返回有效内容")
                return
            except (ModelRequestError, ModelAuthFailed, ModelUnavailable):
                raise
            except httpx.HTTPError as exc:
                raise ModelUnavailable("模型服务连接失败") from exc


async def test_connection(
    config: ModelRuntimeConfig,
    *,
    transport: httpx.AsyncBaseTransport | None = None,
) -> None:
    url = config.base_url.rstrip("/") + "/chat/completions"
    async with httpx.AsyncClient(
        transport=transport,
        timeout=httpx.Timeout(15.0, connect=5.0),
    ) as client:
        try:
            response = await client.post(
                url,
                headers={
                    "Authorization": f"Bearer {config.api_key}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": FIXED_MODEL_NAME,
                    "messages": [
                        {
                            "role": "user",
                            "content": "Reply with OK.",
                        }
                    ],
                    "max_tokens": 1,
                    "stream": False,
                },
            )
        except httpx.HTTPError as exc:
            raise ModelUnavailable("模型服务连接失败") from exc
    if response.status_code in {401, 403}:
        raise ModelAuthFailed("模型服务认证失败")
    if response.status_code == 429 or response.status_code >= 500:
        raise ModelUnavailable("模型服务暂时不可用")
    if response.status_code >= 400:
        raise ModelRequestError("模型连接测试被拒绝")
