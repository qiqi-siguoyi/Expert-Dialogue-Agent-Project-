import uuid

from sqlalchemy import Boolean, ForeignKey, Index, Integer, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class ConversationUsage(Base):
    __tablename__ = "conversation_usage"

    conversation_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("conversations.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
    )
    used_input_tokens: Mapped[int] = mapped_column(
        Integer, default=0, nullable=False
    )
    used_output_tokens: Mapped[int] = mapped_column(
        Integer, default=0, nullable=False
    )
    used_total_tokens: Mapped[int] = mapped_column(
        Integer, default=0, nullable=False
    )
    reserved_tokens: Mapped[int] = mapped_column(
        Integer, default=0, nullable=False
    )
    revision: Mapped[int] = mapped_column(Integer, default=0, nullable=False)


class TokenUsageEvent(Base):
    __tablename__ = "token_usage_events"
    __table_args__ = (
        Index(
            "ix_token_usage_events_user_created",
            "user_id",
            "created_at",
        ),
        Index(
            "ix_token_usage_events_conversation_created",
            "conversation_id",
            "created_at",
        ),
        Index(
            "ix_token_usage_events_agent_created",
            "agent_id",
            "created_at",
        ),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    conversation_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("conversations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    agent_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), nullable=True, index=True
    )
    message_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("messages.id", ondelete="SET NULL"),
        nullable=True,
    )
    purpose: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    model: Mapped[str] = mapped_column(
        String(40), default="4.1flash", nullable=False
    )
    input_tokens: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    output_tokens: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_tokens: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    reserved_tokens: Mapped[int] = mapped_column(
        Integer, default=0, nullable=False
    )
    estimated: Mapped[bool] = mapped_column(
        Boolean, default=False, nullable=False
    )
    status: Mapped[str] = mapped_column(String(24), nullable=False)
