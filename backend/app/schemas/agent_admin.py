import uuid
from typing import Any

from pydantic import BaseModel, Field


class AgentCreate(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    description: str = Field(default="", max_length=2000)
    system_prompt: str = Field(min_length=1, max_length=20000)
    is_enabled: bool = True
    skill_ids: list[uuid.UUID] = Field(default_factory=list)
    tool_ids: list[uuid.UUID] = Field(default_factory=list)
    mcp_tool_ids: list[uuid.UUID] = Field(default_factory=list)


class AgentUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=80)
    description: str | None = Field(default=None, max_length=2000)
    system_prompt: str | None = Field(
        default=None,
        min_length=1,
        max_length=20000,
    )
    is_enabled: bool | None = None
    skill_ids: list[uuid.UUID] | None = None
    tool_ids: list[uuid.UUID] | None = None
    mcp_tool_ids: list[uuid.UUID] | None = None


class AdminAgentRead(BaseModel):
    id: uuid.UUID
    kind: str
    name: str
    description: str
    system_prompt: str
    is_enabled: bool
    user_ids: list[uuid.UUID] = Field(default_factory=list)
    skill_ids: list[uuid.UUID] = Field(default_factory=list)
    tool_ids: list[uuid.UUID] = Field(default_factory=list)
    mcp_tool_ids: list[uuid.UUID] = Field(default_factory=list)


class AgentAssignmentUpdate(BaseModel):
    user_ids: list[uuid.UUID] = Field(default_factory=list, max_length=500)


class SkillCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    description: str = Field(default="", max_length=2000)
    instructions: str = Field(min_length=1, max_length=30000)
    is_enabled: bool = True


class SkillUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    description: str | None = Field(default=None, max_length=2000)
    instructions: str | None = Field(
        default=None,
        min_length=1,
        max_length=30000,
    )
    is_enabled: bool | None = None


class SkillRead(BaseModel):
    id: uuid.UUID
    name: str
    description: str
    instructions: str
    is_enabled: bool


class BuiltinToolRead(BaseModel):
    id: uuid.UUID
    identifier: str
    display_name: str
    description: str
    input_schema: dict[str, Any]
    is_enabled: bool


class BuiltinToolUpdate(BaseModel):
    is_enabled: bool


class McpServerCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    url: str = Field(min_length=8, max_length=1024)
    auth_token: str | None = Field(default=None, max_length=2000)
    is_enabled: bool = True


class McpServerUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    url: str | None = Field(default=None, min_length=8, max_length=1024)
    auth_token: str | None = Field(default=None, max_length=2000)
    is_enabled: bool | None = None


class McpToolRead(BaseModel):
    id: uuid.UUID
    server_id: uuid.UUID
    name: str
    description: str
    input_schema: dict[str, Any]
    risk_level: str
    is_enabled: bool


class McpServerRead(BaseModel):
    id: uuid.UUID
    name: str
    url: str
    auth_token_hint: str | None
    is_enabled: bool
    last_test_status: str
    tools: list[McpToolRead] = Field(default_factory=list)


class McpToolUpdate(BaseModel):
    risk_level: str | None = None
    is_enabled: bool | None = None


class McpTestResult(BaseModel):
    status: str
    message: str
    tools_found: int = 0
