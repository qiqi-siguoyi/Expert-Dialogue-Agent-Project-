import uuid

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import current_admin
from app.core.database import get_db
from app.models import (
    Agent,
    AgentAssignment,
    AgentMcpTool,
    AgentSkill,
    AgentTool,
    DEFAULT_AGENT_ID,
    User,
)
from app.schemas.agent_admin import (
    AdminAgentRead,
    AgentAssignmentUpdate,
    AgentCreate,
    AgentUpdate,
)
from app.services.admin_users import record_admin_action
from app.services.agent_registry import ensure_default_agent

router = APIRouter(
    prefix="/admin",
    tags=["admin-agents"],
    dependencies=[Depends(current_admin)],
)


def _source_ip(request: Request) -> str | None:
    return request.client.host if request.client else None


async def _agent_read(session: AsyncSession, agent: Agent) -> AdminAgentRead:
    user_ids = list(
        (
            await session.scalars(
                select(AgentAssignment.user_id)
                .where(AgentAssignment.agent_id == agent.id)
                .order_by(AgentAssignment.created_at)
            )
        ).all()
    )
    skill_ids = list(
        (
            await session.scalars(
                select(AgentSkill.skill_id).where(
                    AgentSkill.agent_id == agent.id
                )
            )
        ).all()
    )
    tool_ids = list(
        (
            await session.scalars(
                select(AgentTool.tool_id).where(
                    AgentTool.agent_id == agent.id
                )
            )
        ).all()
    )
    mcp_tool_ids = list(
        (
            await session.scalars(
                select(AgentMcpTool.mcp_tool_id).where(
                    AgentMcpTool.agent_id == agent.id
                )
            )
        ).all()
    )
    return AdminAgentRead(
        id=agent.id,
        kind=agent.kind,
        name=agent.name,
        description=agent.description,
        system_prompt=agent.system_prompt,
        is_enabled=agent.is_enabled,
        user_ids=user_ids,
        skill_ids=skill_ids,
        tool_ids=tool_ids,
        mcp_tool_ids=mcp_tool_ids,
    )


@router.get("/agents", response_model=list[AdminAgentRead])
async def list_agents(
    session: AsyncSession = Depends(get_db),
) -> list[AdminAgentRead]:
    await ensure_default_agent(session)
    agents = list(
        (
            await session.scalars(
                select(Agent).order_by(
                    (Agent.kind != "default"),
                    Agent.name,
                )
            )
        ).all()
    )
    return [await _agent_read(session, agent) for agent in agents]


@router.post("/agents", response_model=AdminAgentRead, status_code=201)
async def create_agent(
    payload: AgentCreate,
    request: Request,
    admin: User = Depends(current_admin),
    session: AsyncSession = Depends(get_db),
) -> AdminAgentRead:
    existing = await session.scalar(
        select(Agent.id).where(Agent.name == payload.name.strip())
    )
    if existing is not None:
        raise HTTPException(status_code=409, detail="Agent 名称已存在")
    agent = Agent(
        kind="expert",
        name=payload.name.strip(),
        description=payload.description.strip(),
        system_prompt=payload.system_prompt.strip(),
        is_enabled=payload.is_enabled,
        owner_id=admin.id,
    )
    session.add(agent)
    await session.flush()
    session.add_all(
        [
            AgentSkill(agent_id=agent.id, skill_id=skill_id)
            for skill_id in dict.fromkeys(payload.skill_ids)
        ]
        + [
            AgentTool(agent_id=agent.id, tool_id=tool_id)
            for tool_id in dict.fromkeys(payload.tool_ids)
        ]
        + [
            AgentMcpTool(agent_id=agent.id, mcp_tool_id=tool_id)
            for tool_id in dict.fromkeys(payload.mcp_tool_ids)
        ]
    )
    record_admin_action(
        session,
        actor=admin,
        action="agent_created",
        target_type="agent",
        target_id=agent.id,
        change_summary={"name": agent.name},
        source_ip=_source_ip(request),
    )
    await session.commit()
    return await _agent_read(session, agent)


@router.patch("/agents/{agent_id}", response_model=AdminAgentRead)
async def update_agent(
    agent_id: uuid.UUID,
    payload: AgentUpdate,
    request: Request,
    admin: User = Depends(current_admin),
    session: AsyncSession = Depends(get_db),
) -> AdminAgentRead:
    agent = await session.get(Agent, agent_id)
    if agent is None:
        raise HTTPException(status_code=404, detail="Agent 不存在")
    changes = payload.model_dump(
        exclude_none=True,
        exclude={"skill_ids", "tool_ids", "mcp_tool_ids"},
    )
    if agent.id == DEFAULT_AGENT_ID:
        if changes.get("name") not in {None, "琦琦"}:
            raise HTTPException(status_code=409, detail="默认 Agent 不能改名")
        if changes.get("is_enabled") is False:
            raise HTTPException(status_code=409, detail="默认 Agent 不能停用")
    if "name" in changes:
        duplicate = await session.scalar(
            select(Agent.id).where(
                Agent.name == changes["name"].strip(),
                Agent.id != agent.id,
            )
        )
        if duplicate is not None:
            raise HTTPException(status_code=409, detail="Agent 名称已存在")
        changes["name"] = changes["name"].strip()
    for field, value in changes.items():
        setattr(agent, field, value.strip() if isinstance(value, str) else value)
    if payload.skill_ids is not None:
        await session.execute(
            delete(AgentSkill).where(AgentSkill.agent_id == agent.id)
        )
        session.add_all(
            [
                AgentSkill(agent_id=agent.id, skill_id=skill_id)
                for skill_id in dict.fromkeys(payload.skill_ids)
            ]
        )
    if payload.tool_ids is not None:
        await session.execute(
            delete(AgentTool).where(AgentTool.agent_id == agent.id)
        )
        session.add_all(
            [
                AgentTool(agent_id=agent.id, tool_id=tool_id)
                for tool_id in dict.fromkeys(payload.tool_ids)
            ]
        )
    if payload.mcp_tool_ids is not None:
        await session.execute(
            delete(AgentMcpTool).where(AgentMcpTool.agent_id == agent.id)
        )
        session.add_all(
            [
                AgentMcpTool(agent_id=agent.id, mcp_tool_id=tool_id)
                for tool_id in dict.fromkeys(payload.mcp_tool_ids)
            ]
        )
    record_admin_action(
        session,
        actor=admin,
        action="agent_updated",
        target_type="agent",
        target_id=agent.id,
        change_summary={key: value for key, value in changes.items()},
        source_ip=_source_ip(request),
    )
    await session.commit()
    await session.refresh(agent)
    return await _agent_read(session, agent)


@router.put(
    "/agents/{agent_id}/assignments",
    response_model=AdminAgentRead,
)
async def update_assignments(
    agent_id: uuid.UUID,
    payload: AgentAssignmentUpdate,
    request: Request,
    admin: User = Depends(current_admin),
    session: AsyncSession = Depends(get_db),
) -> AdminAgentRead:
    agent = await session.get(Agent, agent_id)
    if agent is None:
        raise HTTPException(status_code=404, detail="Agent 不存在")
    if agent.kind == "default":
        raise HTTPException(status_code=409, detail="默认 Agent 对所有用户开放")
    unique_ids = list(dict.fromkeys(payload.user_ids))
    if unique_ids:
        users = list(
            (
                await session.scalars(
                    select(User).where(User.id.in_(unique_ids))
                )
            ).all()
        )
        found = {user.id for user in users}
        if found != set(unique_ids):
            raise HTTPException(status_code=404, detail="部分用户不存在")
        if any(user.status != "active" for user in users):
            raise HTTPException(status_code=409, detail="只能分配给已启用用户")
    await session.execute(
        delete(AgentAssignment).where(AgentAssignment.agent_id == agent.id)
    )
    session.add_all(
        [
            AgentAssignment(
                agent_id=agent.id,
                user_id=user_id,
                assigned_by_id=admin.id,
            )
            for user_id in unique_ids
        ]
    )
    record_admin_action(
        session,
        actor=admin,
        action="agent_assignments_updated",
        target_type="agent",
        target_id=agent.id,
        change_summary={"user_ids": [str(value) for value in unique_ids]},
        source_ip=_source_ip(request),
    )
    await session.commit()
    return await _agent_read(session, agent)
