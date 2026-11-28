from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import current_user
from app.core.database import get_db
from app.models import Agent, AgentAssignment, DEFAULT_AGENT_ID, User
from app.schemas.agent import AvailableAgent, AvailableAgentList
from app.services.agent_registry import ensure_default_agent

router = APIRouter(prefix="/agents", tags=["agents"])


@router.get("/available", response_model=AvailableAgentList)
async def available_agents(
    user: User = Depends(current_user),
    session: AsyncSession = Depends(get_db),
) -> AvailableAgentList:
    await ensure_default_agent(session)
    experts = list(
        (
            await session.scalars(
                select(Agent)
                .join(
                    AgentAssignment,
                    AgentAssignment.agent_id == Agent.id,
                )
                .where(
                    AgentAssignment.user_id == user.id,
                    Agent.is_enabled.is_(True),
                    Agent.kind == "expert",
                )
                .order_by(Agent.name)
            )
        ).all()
    )
    default = await session.get(Agent, DEFAULT_AGENT_ID)
    items = []
    if default is not None and default.is_enabled:
        items.append(default)
    items.extend(experts)
    return AvailableAgentList(
        items=[
            AvailableAgent(
                id=agent.id,
                name=agent.name,
                description=agent.description,
                kind=agent.kind,
            )
            for agent in items
        ]
    )
