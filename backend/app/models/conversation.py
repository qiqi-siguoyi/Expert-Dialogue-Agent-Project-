import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, Integer, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.agent import DEFAULT_AGENT_ID
from app.models.base import Base, TimestampDateTime

if TYPE_CHECKING:
    from app.models.attachment import Attachment
    from app.models.message import Message
    from app.models.user import User


class Conversation(Base):
    __tablename__ = "conversations"

    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    agent_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("agents.id", ondelete="RESTRICT"),
        default=DEFAULT_AGENT_ID,
        nullable=False,
        index=True,
    )
    title: Mapped[str] = mapped_column(String(120), default="新对话")
    token_limit: Mapped[int] = mapped_column(
        Integer, default=500_000, nullable=False
    )
    last_message_at: Mapped[datetime | None] = mapped_column(
        TimestampDateTime,
        nullable=True,
    )
    user: Mapped["User"] = relationship(back_populates="conversations")
    messages: Mapped[list["Message"]] = relationship(
        back_populates="conversation", cascade="all, delete-orphan"
    )
    attachments: Mapped[list["Attachment"]] = relationship(
        back_populates="conversation", cascade="all, delete-orphan"
    )
