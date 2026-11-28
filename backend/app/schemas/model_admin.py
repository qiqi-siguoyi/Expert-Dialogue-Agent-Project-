import uuid
from datetime import datetime

from pydantic import BaseModel, Field, field_validator

from app.services.model_gateway import FIXED_MODEL_NAME


class ModelConfigUpdate(BaseModel):
    base_url: str = Field(min_length=8, max_length=512)
    api_key: str | None = Field(default=None, max_length=512)
    context_token_limit: int = Field(gt=0)
    model_name: str = FIXED_MODEL_NAME

    @field_validator("base_url")
    @classmethod
    def validate_base_url(cls, value: str) -> str:
        normalized = value.strip().rstrip("/")
        if not normalized.startswith(("https://", "http://")):
            raise ValueError("模型服务地址必须以 http:// 或 https:// 开头")
        return normalized

    @field_validator("model_name")
    @classmethod
    def fixed_model_name(cls, value: str) -> str:
        if value != FIXED_MODEL_NAME:
            raise ValueError("模型名称固定为 4.1flash")
        return value


class ModelConfigRead(BaseModel):
    base_url: str
    model_name: str
    context_token_limit: int
    api_key_hint: str | None
    last_test_status: str


class ModelTestResult(BaseModel):
    status: str
    message: str


class SystemSettingsRead(BaseModel):
    default_conversation_token_limit: int
    recent_token_budget: int
    summary_token_budget: int
    output_token_reserve: int
    warning_threshold: int
    tool_timeout_seconds: int
    max_tool_rounds: int


class SystemSettingsUpdate(SystemSettingsRead):
    default_conversation_token_limit: int = Field(gt=0)
    recent_token_budget: int = Field(gt=0)
    summary_token_budget: int = Field(gt=0)
    output_token_reserve: int = Field(gt=0)
    warning_threshold: int = Field(ge=1, le=100)
    tool_timeout_seconds: int = Field(gt=0, le=300)
    max_tool_rounds: int = Field(gt=0, le=20)


class UsageBucket(BaseModel):
    label: str
    input_tokens: int
    output_tokens: int
    total_tokens: int
    event_count: int


class UsageSummary(BaseModel):
    days: int
    input_tokens: int
    output_tokens: int
    total_tokens: int
    event_count: int
    by_day: list[UsageBucket]
    by_user: list[UsageBucket]
    by_agent: list[UsageBucket]
    by_purpose: list[UsageBucket]


class UsageEventRead(BaseModel):
    id: uuid.UUID
    user_id: uuid.UUID
    user_name: str
    conversation_id: uuid.UUID
    agent_id: uuid.UUID | None
    purpose: str
    input_tokens: int
    output_tokens: int
    total_tokens: int
    estimated: bool
    status: str
    created_at: datetime


class UsageEventList(BaseModel):
    items: list[UsageEventRead]
    next_cursor: str | None
