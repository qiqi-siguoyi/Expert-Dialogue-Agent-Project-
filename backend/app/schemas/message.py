import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.services.retrieval import Citation


class ChatRequest(BaseModel):
    content: str = Field(min_length=1, max_length=8000)


class MessageRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    conversation_id: uuid.UUID
    role: Literal["user", "assistant"]
    content: str
    status: Literal["pending", "completed", "stopped", "failed"]
    model: str | None
    error_code: str | None
    created_at: datetime
    citations: list[Citation] = Field(default_factory=list)


class MessageList(BaseModel):
    items: list[MessageRead]


class ToolConfirmationRequest(BaseModel):
    approved: bool
