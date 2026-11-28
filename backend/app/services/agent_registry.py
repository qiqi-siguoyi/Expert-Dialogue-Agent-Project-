import uuid

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Agent, AgentAssignment, DEFAULT_AGENT_ID, User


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
