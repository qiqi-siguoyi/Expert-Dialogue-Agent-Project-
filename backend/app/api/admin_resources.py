import uuid

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import current_admin
from app.core.database import get_db
from app.core.secrets import SecretCipher
from app.models import (
    BuiltinTool,
    McpServer,
    McpTool,
    Skill,
    User,
)
from app.schemas.agent_admin import (
    BuiltinToolRead,
    BuiltinToolUpdate,
    McpServerCreate,
    McpServerRead,
    McpServerUpdate,
    McpToolRead,
    McpToolUpdate,
    SkillCreate,
    SkillRead,
    SkillUpdate,
)
from app.services.admin_users import record_admin_action

router = APIRouter(
    prefix="/admin",
    tags=["admin-resources"],
    dependencies=[Depends(current_admin)],
)


def _source_ip(request: Request) -> str | None:
    return request.client.host if request.client else None


@router.get("/skills", response_model=list[SkillRead])
async def list_skills(session: AsyncSession = Depends(get_db)) -> list[Skill]:
    return list((await session.scalars(select(Skill).order_by(Skill.name))).all())


@router.post("/skills", response_model=SkillRead, status_code=201)
async def create_skill(
    payload: SkillCreate,
    request: Request,
    admin: User = Depends(current_admin),
    session: AsyncSession = Depends(get_db),
) -> Skill:
    existing = await session.scalar(
        select(Skill.id).where(Skill.name == payload.name.strip())
    )
    if existing is not None:
        raise HTTPException(status_code=409, detail="技能名称已存在")
    skill = Skill(
        name=payload.name.strip(),
        description=payload.description.strip(),
        instructions=payload.instructions,
        is_enabled=payload.is_enabled,
    )
    session.add(skill)
    await session.flush()
    record_admin_action(
        session,
        actor=admin,
        action="skill_created",
        target_type="skill",
        target_id=skill.id,
        change_summary={"name": skill.name},
        source_ip=_source_ip(request),
    )
    await session.commit()
    await session.refresh(skill)
    return skill


@router.patch("/skills/{skill_id}", response_model=SkillRead)
async def update_skill(
    skill_id: uuid.UUID,
    payload: SkillUpdate,
    request: Request,
    admin: User = Depends(current_admin),
    session: AsyncSession = Depends(get_db),
) -> Skill:
    skill = await session.get(Skill, skill_id)
    if skill is None:
        raise HTTPException(status_code=404, detail="技能不存在")
    changes = payload.model_dump(exclude_none=True)
    if "name" in changes:
        duplicate = await session.scalar(
            select(Skill.id).where(
                Skill.name == changes["name"].strip(),
                Skill.id != skill.id,
            )
        )
        if duplicate is not None:
            raise HTTPException(status_code=409, detail="技能名称已存在")
    for field, value in changes.items():
        setattr(skill, field, value.strip() if isinstance(value, str) else value)
    record_admin_action(
        session,
        actor=admin,
        action="skill_updated",
        target_type="skill",
        target_id=skill.id,
        change_summary=changes,
        source_ip=_source_ip(request),
    )
    await session.commit()
    await session.refresh(skill)
    return skill


@router.get("/tools", response_model=list[BuiltinToolRead])
async def list_tools(session: AsyncSession = Depends(get_db)) -> list[BuiltinTool]:
    return list(
        (await session.scalars(select(BuiltinTool).order_by(BuiltinTool.identifier))).all()
    )


@router.patch("/tools/{tool_id}", response_model=BuiltinToolRead)
async def update_tool(
    tool_id: uuid.UUID,
    payload: BuiltinToolUpdate,
    request: Request,
    admin: User = Depends(current_admin),
    session: AsyncSession = Depends(get_db),
) -> BuiltinTool:
    tool = await session.get(BuiltinTool, tool_id)
    if tool is None:
        raise HTTPException(status_code=404, detail="工具不存在")
    tool.is_enabled = payload.is_enabled
    record_admin_action(
        session,
        actor=admin,
        action="builtin_tool_updated",
        target_type="builtin_tool",
        target_id=tool.id,
        change_summary={"is_enabled": payload.is_enabled},
        source_ip=_source_ip(request),
    )
    await session.commit()
    await session.refresh(tool)
    return tool


def _mcp_read(server: McpServer, tools: list[McpTool]) -> McpServerRead:
    return McpServerRead(
        id=server.id,
        name=server.name,
        url=server.url,
        auth_token_hint=server.auth_token_hint,
        is_enabled=server.is_enabled,
        last_test_status=server.last_test_status,
        tools=[
            McpToolRead(
                id=tool.id,
                server_id=tool.server_id,
                name=tool.name,
                description=tool.description,
                input_schema=tool.input_schema,
                risk_level=tool.risk_level,
                is_enabled=tool.is_enabled,
            )
            for tool in tools
        ],
    )


@router.get("/mcp-servers", response_model=list[McpServerRead])
async def list_mcp_servers(
    session: AsyncSession = Depends(get_db),
) -> list[McpServerRead]:
    servers = list(
        (
            await session.scalars(
                select(McpServer).order_by(McpServer.name)
            )
        ).all()
    )
    result: list[McpServerRead] = []
    for server in servers:
        tools = list(
            (
                await session.scalars(
                    select(McpTool)
                    .where(McpTool.server_id == server.id)
                    .order_by(McpTool.name)
                )
            ).all()
        )
        result.append(_mcp_read(server, tools))
    return result


@router.post("/mcp-servers", response_model=McpServerRead, status_code=201)
async def create_mcp_server(
    payload: McpServerCreate,
    request: Request,
    admin: User = Depends(current_admin),
    session: AsyncSession = Depends(get_db),
) -> McpServerRead:
    existing = await session.scalar(
        select(McpServer.id).where(McpServer.name == payload.name.strip())
    )
    if existing is not None:
        raise HTTPException(status_code=409, detail="MCP 服务名称已存在")
    cipher = SecretCipher(request.app.state.settings.secret_encryption_key)
    server = McpServer(
        name=payload.name.strip(),
        url=payload.url.strip(),
        is_enabled=payload.is_enabled,
        auth_token_ciphertext=(
            cipher.encrypt(payload.auth_token) if payload.auth_token else None
        ),
        auth_token_hint=(
            f"****{payload.auth_token[-4:]}" if payload.auth_token else None
        ),
    )
    session.add(server)
    await session.flush()
    record_admin_action(
        session,
        actor=admin,
        action="mcp_server_created",
        target_type="mcp_server",
        target_id=server.id,
        change_summary={"name": server.name, "url": server.url},
        source_ip=_source_ip(request),
    )
    await session.commit()
    return _mcp_read(server, [])


@router.patch("/mcp-servers/{server_id}", response_model=McpServerRead)
async def update_mcp_server(
    server_id: uuid.UUID,
    payload: McpServerUpdate,
    request: Request,
    admin: User = Depends(current_admin),
    session: AsyncSession = Depends(get_db),
) -> McpServerRead:
    server = await session.get(McpServer, server_id)
    if server is None:
        raise HTTPException(status_code=404, detail="MCP 服务不存在")
    changes = payload.model_dump(exclude_none=True)
    token = changes.pop("auth_token", None)
    if "name" in changes:
        duplicate = await session.scalar(
            select(McpServer.id).where(
                McpServer.name == changes["name"].strip(),
                McpServer.id != server.id,
            )
        )
        if duplicate is not None:
            raise HTTPException(status_code=409, detail="MCP 服务名称已存在")
    for field, value in changes.items():
        setattr(server, field, value.strip() if isinstance(value, str) else value)
    if token:
        cipher = SecretCipher(request.app.state.settings.secret_encryption_key)
        server.auth_token_ciphertext = cipher.encrypt(token)
        server.auth_token_hint = f"****{token[-4:]}"
    record_admin_action(
        session,
        actor=admin,
        action="mcp_server_updated",
        target_type="mcp_server",
        target_id=server.id,
        change_summary={
            "fields": list(changes),
            "auth_token_changed": bool(token),
        },
        source_ip=_source_ip(request),
    )
    await session.commit()
    tools = list(
        (
            await session.scalars(
                select(McpTool).where(McpTool.server_id == server.id)
            )
        ).all()
    )
    return _mcp_read(server, tools)


@router.patch("/mcp-tools/{tool_id}", response_model=McpToolRead)
async def update_mcp_tool(
    tool_id: uuid.UUID,
    payload: McpToolUpdate,
    request: Request,
    admin: User = Depends(current_admin),
    session: AsyncSession = Depends(get_db),
) -> McpToolRead:
    tool = await session.get(McpTool, tool_id)
    if tool is None:
        raise HTTPException(status_code=404, detail="MCP 工具不存在")
    if payload.risk_level is not None:
        if payload.risk_level not in {"read_only", "side_effecting"}:
            raise HTTPException(status_code=422, detail="风险级别无效")
        tool.risk_level = payload.risk_level
    if payload.is_enabled is not None:
        tool.is_enabled = payload.is_enabled
    record_admin_action(
        session,
        actor=admin,
        action="mcp_tool_risk_updated",
        target_type="mcp_tool",
        target_id=tool.id,
        change_summary=payload.model_dump(exclude_none=True),
        source_ip=_source_ip(request),
    )
    await session.commit()
    return McpToolRead(
        id=tool.id,
        server_id=tool.server_id,
        name=tool.name,
        description=tool.description,
        input_schema=tool.input_schema,
        risk_level=tool.risk_level,
        is_enabled=tool.is_enabled,
    )
