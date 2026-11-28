import json

import httpx
import pytest

from app.core.config import Settings
from app.services.model import DeepSeekClient


@pytest.mark.asyncio
async def test_deepseek_client_parses_content_and_usage():
    stream_body = (
        'data: {"choices":[{"delta":{"content":"你"}}]}\n\n'
        'data: {"choices":[{"delta":{"content":"好"}}]}\n\n'
        'data: {"choices":[{"delta":{},"finish_reason":"stop"}],'
        '"usage":{"prompt_tokens":3,"completion_tokens":2}}\n\n'
        "data: [DONE]\n\n"
    )

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.headers["authorization"] == "Bearer test-key"
        return httpx.Response(200, text=stream_body)

    client = DeepSeekClient(
        Settings(
            deepseek_api_key="test-key",
            session_secret="test-session-secret-at-least-32-bytes",
        ),
        transport=httpx.MockTransport(handler),
    )
    chunks = [
        chunk
        async for chunk in client.stream(
            [{"role": "user", "content": "hi"}],
            "deepseek-chat",
        )
    ]

    assert "".join(chunk.content for chunk in chunks) == "你好"
    assert chunks[-1].usage == {"prompt_tokens": 3, "completion_tokens": 2}


@pytest.mark.asyncio
async def test_deepseek_client_forwards_multimodal_content_parts():
    stream_body = (
        'data: {"choices":[{"delta":{"content":"看到图片了"}}]}\n\n'
        "data: [DONE]\n\n"
    )
    multimodal_content = [
        {"type": "text", "text": "分析这张图片"},
        {
            "type": "image_url",
            "image_url": {
                "url": "data:image/jpeg;base64,AAAA",
                "detail": "auto",
            },
        },
    ]

    def handler(request: httpx.Request) -> httpx.Response:
        payload = json.loads(request.read())
        parts = payload["messages"][0]["content"]
        assert parts == multimodal_content
        return httpx.Response(200, text=stream_body)

    client = DeepSeekClient(
        Settings(
            deepseek_api_key="test-key",
            session_secret="test-session-secret-at-least-32-bytes",
        ),
        transport=httpx.MockTransport(handler),
    )
    chunks = [
        chunk
        async for chunk in client.stream(
            [{"role": "user", "content": multimodal_content}],
            "multimodal-test",
        )
    ]

    assert "".join(chunk.content for chunk in chunks) == "看到图片了"
