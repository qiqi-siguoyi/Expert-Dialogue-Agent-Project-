import uuid

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import (
    Agent,
    AgentAssignment,
    AgentTool,
    BuiltinTool,
    DEFAULT_AGENT_ID,
    User,
)


async def ensure_default_agent(session: AsyncSession) -> Agent:
    agent = await session.get(Agent, DEFAULT_AGENT_ID)
    if agent is None:
        agent = Agent(
            id=DEFAULT_AGENT_ID,
            kind="default",
            name="琦琦",
            description="XIAOWEI 的温暖默认助手",
            system_prompt="你叫琦琦，请温柔、准确、清晰地帮助用户。",
            is_enabled=True,
        )
        session.add(agent)
        await session.flush()
    return agent


async def ensure_default_resources(session: AsyncSession) -> None:
    agent = await ensure_default_agent(session)
    tool = await session.scalar(
        select(BuiltinTool).where(
            BuiltinTool.identifier == "document_search"
        )
    )
    if tool is None:
        tool = BuiltinTool(
            identifier="document_search",
            display_name="文档检索",
            description="检索当前会话中已索引的附件片段。",
            input_schema={
                "type": "object",
                "properties": {
                    "query": {"type": "string"},
                    "top_k": {
                        "type": "integer",
                        "minimum": 1,
                        "maximum": 6,
                    },
                },
                "required": ["query"],
            },
            is_enabled=True,
        )
        session.add(tool)
        await session.flush()
    binding = await session.scalar(
        select(AgentTool.id).where(
            AgentTool.agent_id == agent.id,
            AgentTool.tool_id == tool.id,
        )
    )
    if binding is None:
        session.add(AgentTool(agent_id=agent.id, tool_id=tool.id))
        await session.flush()


async def require_agent_access(
    session: AsyncSession,
    user: User,
    agent_id: uuid.UUID,
) -> Agent:
    agent = await session.get(Agent, agent_id)
    if agent is None or not agent.is_enabled:
        raise HTTPException(
            status_code=403,
            detail={"code": "agent_unavailable", "message": "Agent 不可用"},
        )
    if agent.kind == "default" and agent.id == DEFAULT_AGENT_ID:
        return agent
    assignment = await session.scalar(
        select(AgentAssignment.id).where(
            AgentAssignment.agent_id == agent.id,
            AgentAssignment.user_id == user.id,
        )
    )
    if assignment is None:
        raise HTTPException(
            status_code=403,
            detail={
                "code": "agent_access_denied",
                "message": "你没有该 Agent 的访问权限",
            },
        )
    return agent
