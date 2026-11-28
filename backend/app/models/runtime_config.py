import uuid

from sqlalchemy import ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class RuntimeModelConfig(Base):
    __tablename__ = "runtime_model_config"

    singleton_key: Mapped[str] = mapped_column(
        String(20), unique=True, default="global", nullable=False
    )
    base_url: Mapped[str] = mapped_column(
        String(512), default="https://api.deepseek.com", nullable=False
    )
    model_name: Mapped[str] = mapped_column(
        String(40), default="4.1flash", nullable=False
    )
    context_token_limit: Mapped[int] = mapped_column(
        Integer, default=32_000, nullable=False
    )
    api_key_ciphertext: Mapped[str | None] = mapped_column(Text, nullable=True)
    api_key_hint: Mapped[str | None] = mapped_column(String(24), nullable=True)
    last_test_status: Mapped[str] = mapped_column(
        String(24), default="untested", nullable=False
    )
    updated_by_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
