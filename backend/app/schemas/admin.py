import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field

UserStatus = Literal["pending", "active", "rejected", "disabled"]


class RejectUserRequest(BaseModel):
    reason: str = Field(min_length=1, max_length=500)


class AdminUserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: EmailStr
    display_name: str
    role: str
    status: str
    status_reason: str | None = None
    reviewed_by_id: uuid.UUID | None = None
    reviewed_at: datetime | None = None
    last_login_at: datetime | None = None
    created_at: datetime


class AdminUserList(BaseModel):
    items: list[AdminUserRead]
    next_cursor: str | None = None
    total: int = 0


class AdminAuditRead(BaseModel):
    id: uuid.UUID
    actor_id: uuid.UUID | None
    actor_display_name: str | None
    action: str
    target_type: str
    target_id: uuid.UUID
    change_summary: dict[str, Any]
    source_ip: str | None
    created_at: datetime


class AdminAuditList(BaseModel):
    items: list[AdminAuditRead]
    next_cursor: str | None = None


class ConversationTokenLimitUpdate(BaseModel):
    token_limit: int = Field(gt=0)


class ConversationUsageRead(BaseModel):
    conversation_id: uuid.UUID
    token_limit: int
    used_input_tokens: int
    used_output_tokens: int
    used_total_tokens: int
    reserved_tokens: int
    remaining_tokens: int
    revision: int
