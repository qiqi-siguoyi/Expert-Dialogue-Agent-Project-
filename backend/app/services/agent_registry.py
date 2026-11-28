import uuid
from dataclasses import dataclass
from typing import Any

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import (
    Agent,
    AgentAssignment,
    AgentMcpTool,
    AgentSkill,
    AgentTool,
    BuiltinTool,
    DEFAULT_AGENT_ID,
    McpServer,
    McpTool,
    Skill,
    User,
)


@dataclass(frozen=True)
class SkillSnapshot:
    name: str
    description: str
    instructions: str


@dataclass(frozen=True)
class ToolSnapshot:
    name: str
    description: str
    input_schema: dict[str, Any]
    risk_level: str
    source: str
    server_id: uuid.UUID | None = None


@dataclass(frozen=True)
class AgentSnapshot:
    agent_id: uuid.UUID
    name: str
    system_prompt: str
    skills: tuple[SkillSnapshot, ...]
    tools: tuple[ToolSnapshot, ...]

    @property
    def tool_schemas(self) -> list[dict[str, Any]]:
        schemas = [
            {
                "type": "function",
                "function": {
                    "name": tool.name,
                    "description": tool.description,
                    "parameters": tool.input_schema,
                },
            }
            for tool in self.tools
        ]
        if self.skills:
            schemas.append(
                {
                    "type": "function",
                    "function": {
                        "name": "load_skill",
                        "description": "按名称加载已绑定的 Markdown 技能。",
                        "parameters": {
                            "type": "object",
                            "properties": {
                                "name": {
                                    "type": "string",
                                    "enum": [
                                        skill.name for skill in self.skills
                                    ],
                                }
                            },
                            "required": ["name"],
                        },
                    },
                }
            )
        return schemas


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


async def load_agent_snapshot(
    session: AsyncSession,
    user: User,
    agent_id: uuid.UUID,
) -> AgentSnapshot:
    agent = await require_agent_access(session, user, agent_id)
    skills = list(
        (
            await session.scalars(
                select(Skill)
                .join(AgentSkill, AgentSkill.skill_id == Skill.id)
                .where(
                    AgentSkill.agent_id == agent.id,
                    Skill.is_enabled.is_(True),
                )
                .order_by(Skill.name)
            )
        ).all()
    )
    builtins = list(
        (
            await session.scalars(
                select(BuiltinTool)
                .join(AgentTool, AgentTool.tool_id == BuiltinTool.id)
                .where(
                    AgentTool.agent_id == agent.id,
                    BuiltinTool.is_enabled.is_(True),
                )
                .order_by(BuiltinTool.identifier)
            )
        ).all()
    )
    mcp_rows = list(
        (
            await session.execute(
                select(McpTool, McpServer)
                .join(AgentMcpTool, AgentMcpTool.mcp_tool_id == McpTool.id)
                .join(McpServer, McpServer.id == McpTool.server_id)
                .where(
                    AgentMcpTool.agent_id == agent.id,
                    McpTool.is_enabled.is_(True),
                    McpServer.is_enabled.is_(True),
                )
                .order_by(McpTool.name)
            )
        ).all()
    )
    tools = [
        ToolSnapshot(
            name=tool.identifier,
            description=tool.description,
            input_schema=tool.input_schema,
            risk_level="read_only",
            source="builtin",
        )
        for tool in builtins
    ]
    tools.extend(
        ToolSnapshot(
            name=tool.name,
            description=tool.description,
            input_schema=tool.input_schema,
            risk_level=tool.risk_level,
            source="mcp",
            server_id=server.id,
        )
        for tool, server in mcp_rows
    )
    return AgentSnapshot(
        agent_id=agent.id,
        name=agent.name,
        system_prompt=agent.system_prompt,
        skills=tuple(
            SkillSnapshot(
                name=skill.name,
                description=skill.description,
                instructions=skill.instructions,
            )
            for skill in skills
        ),
        tools=tuple(tools),
    )
