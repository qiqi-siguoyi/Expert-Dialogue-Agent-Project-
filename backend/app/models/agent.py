import uuid

from sqlalchemy import Boolean, ForeignKey, String, Text, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base

DEFAULT_AGENT_ID = uuid.UUID("00000000-0000-0000-0000-000000000041")


class Agent(Base):
    __tablename__ = "agents"

    kind: Mapped[str] = mapped_column(
        String(16), default="expert", nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(
        String(80), unique=True, nullable=False
    )
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    system_prompt: Mapped[str] = mapped_column(
        Text, default="", nullable=False
    )
    is_enabled: Mapped[bool] = mapped_column(
        Boolean, default=True, nullable=False, index=True
    )
    owner_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )


class AgentAssignment(Base):
    __tablename__ = "agent_assignments"

    agent_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("agents.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    assigned_by_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    __table_args__ = (
        UniqueConstraint(
            "agent_id",
            "user_id",
            name="uq_agent_assignment",
        ),
    )
