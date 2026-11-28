import json

import httpx
import pytest

from app.services.model_gateway import FixedModelGateway, ModelRuntimeConfig


@pytest.mark.asyncio
async def test_gateway_always_sends_41flash_and_max_tokens():
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen.update(json.loads(request.read()))
        return httpx.Response(
            200,
            text=(
                'data: {"choices":[{"delta":{"content":"好"}}]}\n\n'
                'data: {"choices":[],"usage":'
                '{"prompt_tokens":2,"completion_tokens":1}}\n\n'
                "data: [DONE]\n\n"
            ),
        )

    gateway = FixedModelGateway(
        ModelRuntimeConfig(
            base_url="https://model.example/v1",
            api_key="secret",
            context_token_limit=32000,
        ),
        transport=httpx.MockTransport(handler),
    )
    chunks = [
        chunk
        async for chunk in gateway.stream(
            [{"role": "user", "content": "hi"}],
            max_tokens=512,
        )
    ]

    assert seen["model"] == "4.1flash"
    assert seen["max_tokens"] == 512
    assert "".join(chunk.content for chunk in chunks) == "好"
    assert chunks[-1].usage == {
        "prompt_tokens": 2,
        "completion_tokens": 1,
    }
