import json

import httpx
import pytest

from app.services.model_gateway import FixedModelGateway, ModelRuntimeConfig


@pytest.mark.asyncio
async def test_fixed_gateway_parses_content_and_usage():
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

    client = FixedModelGateway(
        ModelRuntimeConfig(
            base_url="https://model.example/v1",
            api_key="test-key",
            context_token_limit=32_000,
        ),
        transport=httpx.MockTransport(handler),
    )
    chunks = [
        chunk
        async for chunk in client.stream(
            [{"role": "user", "content": "hi"}],
            max_tokens=512,
        )
    ]

    assert "".join(chunk.content for chunk in chunks) == "你好"
    assert chunks[-1].usage == {"prompt_tokens": 3, "completion_tokens": 2}


@pytest.mark.asyncio
async def test_fixed_gateway_forwards_multimodal_content_parts():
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
        assert payload["model"] == "4.1flash"
        assert payload["messages"][0]["content"] == multimodal_content
        return httpx.Response(200, text=stream_body)

    client = FixedModelGateway(
        ModelRuntimeConfig(
            base_url="https://model.example/v1",
            api_key="test-key",
            context_token_limit=32_000,
        ),
        transport=httpx.MockTransport(handler),
    )
    chunks = [
        chunk
        async for chunk in client.stream(
            [{"role": "user", "content": multimodal_content}],
            max_tokens=512,
        )
    ]

    assert "".join(chunk.content for chunk in chunks) == "看到图片了"
