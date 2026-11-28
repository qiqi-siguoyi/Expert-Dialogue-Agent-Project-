from sqlalchemy import Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class SystemSettings(Base):
    __tablename__ = "system_settings"

    singleton_key: Mapped[str] = mapped_column(
        String(20), unique=True, default="global", nullable=False
    )
    default_conversation_token_limit: Mapped[int] = mapped_column(
        Integer, default=500_000, nullable=False
    )
    recent_token_budget: Mapped[int] = mapped_column(
        Integer, default=12_000, nullable=False
    )
    summary_token_budget: Mapped[int] = mapped_column(
        Integer, default=4_000, nullable=False
    )
    output_token_reserve: Mapped[int] = mapped_column(
        Integer, default=4_000, nullable=False
    )
    warning_threshold: Mapped[int] = mapped_column(
        Integer, default=80, nullable=False
    )
    tool_timeout_seconds: Mapped[int] = mapped_column(
        Integer, default=30, nullable=False
    )
    max_tool_rounds: Mapped[int] = mapped_column(
        Integer, default=6, nullable=False
    )
