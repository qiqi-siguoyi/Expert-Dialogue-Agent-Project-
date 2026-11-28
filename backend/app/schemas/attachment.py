import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict


class AttachmentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    conversation_id: uuid.UUID
    original_name: str
    content_type: str
    size_bytes: int
    kind: Literal["document", "image"]
    status: Literal["uploaded", "processing", "ready", "failed"]
    error_message: str | None
    created_at: datetime
    updated_at: datetime
