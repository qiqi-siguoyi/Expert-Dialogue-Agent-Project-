import uuid
from collections.abc import AsyncIterator
from dataclasses import dataclass

import pytest

from app.services.agent_registry import AgentSnapshot, SkillSnapshot
from app.services.agent_runtime import AgentRuntime
from app.services.model import ModelStreamChunk, ToolCall
from tests.helpers import login_admin, register_and_approve_user


class ScriptedGateway:
    def __init__(self, chunks):
        self.chunks = list(chunks)
        self.calls = []

    async def stream(
        self,
        messages,
        *,
        max_tokens,
        tools=None,
    ) -> AsyncIterator[ModelStreamChunk]:
        self.calls.append(
            {
                "messages": messages,
                "max_tokens": max_tokens,
                "tools": tools or [],
            }
        )
        yield self.chunks.pop(0)


class FakeToolRegistry:
    async def execute(self, tool_call, **kwargs):
        del tool_call, kwargs
        return "保持语气自然的完整技能指令"


class FakeQuota:
    async def reserve(self, *, estimated_tokens):
        return estimated_tokens

    async def settle(self, **kwargs):
        return None


@pytest.mark.asyncio
async def test_agent_runtime_executes_load_skill_and_returns_model_answer():
    gateway = ScriptedGateway(
        [
            ModelStreamChunk(
                tool_calls=[
                    ToolCall(
                        id="call-1",
                        name="load_skill",
                        arguments='{"name":"文案润色"}',
                    )
                ]
            ),
            ModelStreamChunk(content="已经按技能润色"),
        ]
    )
    runtime = AgentRuntime(gateway=gateway, tools=FakeToolRegistry())
    snapshot = AgentSnapshot(
        agent_id=uuid.UUID("00000000-0000-0000-0000-000000000041"),
        name="琦琦",
        system_prompt="你是琦琦",
        skills=(
            SkillSnapshot(
                name="文案润色",
                description="润色文字",
                instructions="保持语气自然",
            ),
        ),
        tools=(),
    )
    events = [
        event
        async for event in runtime.stream(
            snapshot=snapshot,
            conversation_id=uuid.uuid4(),
            user_id=uuid.uuid4(),
            messages=[{"role": "user", "content": "润色"}],
            quota=FakeQuota(),
        )
    ]

    assert any(
        event.name == "delta"
        and event.data["content"] == "已经按技能润色"
        for event in events
    )
    assert gateway.calls[0]["tools"][0]["function"]["name"] == "load_skill"
    assert len(gateway.calls) == 2


def test_agent_edit_affects_the_next_existing_conversation_message(client):
    login_admin(client)
    expert = client.post(
        "/api/admin/agents",
        json={
            "name": "提示词专家",
            "description": "测试提示词",
            "system_prompt": "旧提示词",
        },
    ).json()
    client.post("/api/auth/logout")
    user = register_and_approve_user(
        client,
        "edit@example.com",
        "Edit",
    )
    client.post("/api/auth/logout")
    login_admin(client)
    client.put(
        f"/api/admin/agents/{expert['id']}/assignments",
        json={"user_ids": [user["id"]]},
    )
    client.post("/api/auth/logout")
    client.post(
        "/api/auth/login",
        json={
            "email": "edit@example.com",
            "password": "correct-horse-battery",
        },
    )
    conversation = client.post(
        "/api/conversations",
        json={"agent_id": expert["id"]},
    ).json()
    client.post(
        f"/api/conversations/{conversation['id']}/messages/stream",
        json={"content": "第一轮"},
    )

    client.post("/api/auth/logout")
    login_admin(client)
    client.patch(
        f"/api/admin/agents/{expert['id']}",
        json={"system_prompt": "新提示词"},
    )
    client.post("/api/auth/logout")
    client.post(
        "/api/auth/login",
        json={
            "email": "edit@example.com",
            "password": "correct-horse-battery",
        },
    )
    client.post(
        f"/api/conversations/{conversation['id']}/messages/stream",
        json={"content": "第二轮"},
    )

    system_content = client.app.state.model.calls[-1][0]["content"]
    assert "新提示词" in system_content
    assert "旧提示词" not in system_content
