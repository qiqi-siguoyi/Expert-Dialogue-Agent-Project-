"""add runtime model and system settings

Revision ID: 0005_runtime_model
Revises: 0004_admin_audit
Create Date: 2026-11-29 03:20:00

"""
import uuid
from datetime import UTC, datetime
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0005_runtime_model"
down_revision: Union[str, None] = "0004_admin_audit"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "runtime_model_config",
        sa.Column("singleton_key", sa.String(length=20), nullable=False),
        sa.Column(
            "base_url",
            sa.String(length=512),
            nullable=False,
            server_default="https://api.deepseek.com",
        ),
        sa.Column(
            "model_name",
            sa.String(length=40),
            nullable=False,
            server_default="4.1flash",
        ),
        sa.Column(
            "context_token_limit",
            sa.Integer(),
            nullable=False,
            server_default="32000",
        ),
        sa.Column("api_key_ciphertext", sa.Text(), nullable=True),
        sa.Column("api_key_hint", sa.String(length=24), nullable=True),
        sa.Column(
            "last_test_status",
            sa.String(length=24),
            nullable=False,
            server_default="untested",
        ),
        sa.Column("updated_by_id", sa.Uuid(), nullable=True),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(
            ["updated_by_id"],
            ["users.id"],
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("singleton_key"),
    )
    op.create_table(
        "system_settings",
        sa.Column("singleton_key", sa.String(length=20), nullable=False),
        sa.Column(
            "default_conversation_token_limit",
            sa.Integer(),
            nullable=False,
            server_default="500000",
        ),
        sa.Column(
            "recent_token_budget",
            sa.Integer(),
            nullable=False,
            server_default="12000",
        ),
        sa.Column(
            "summary_token_budget",
            sa.Integer(),
            nullable=False,
            server_default="4000",
        ),
        sa.Column(
            "output_token_reserve",
            sa.Integer(),
            nullable=False,
            server_default="4000",
        ),
        sa.Column(
            "warning_threshold",
            sa.Integer(),
            nullable=False,
            server_default="80",
        ),
        sa.Column(
            "tool_timeout_seconds",
            sa.Integer(),
            nullable=False,
            server_default="30",
        ),
        sa.Column(
            "max_tool_rounds",
            sa.Integer(),
            nullable=False,
            server_default="6",
        ),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("singleton_key"),
    )
    now = datetime.now(UTC).replace(tzinfo=None)
    op.bulk_insert(
        sa.table(
            "runtime_model_config",
            sa.column("id", sa.Uuid()),
            sa.column("singleton_key", sa.String()),
            sa.column("base_url", sa.String()),
            sa.column("model_name", sa.String()),
            sa.column("context_token_limit", sa.Integer()),
            sa.column("last_test_status", sa.String()),
            sa.column("created_at", sa.DateTime()),
            sa.column("updated_at", sa.DateTime()),
        ),
        [
            {
                "id": uuid.uuid4(),
                "singleton_key": "global",
                "base_url": "https://api.deepseek.com",
                "model_name": "4.1flash",
                "context_token_limit": 32_000,
                "last_test_status": "untested",
                "created_at": now,
                "updated_at": now,
            }
        ],
    )
    op.bulk_insert(
        sa.table(
            "system_settings",
            sa.column("id", sa.Uuid()),
            sa.column("singleton_key", sa.String()),
            sa.column("default_conversation_token_limit", sa.Integer()),
            sa.column("recent_token_budget", sa.Integer()),
            sa.column("summary_token_budget", sa.Integer()),
            sa.column("output_token_reserve", sa.Integer()),
            sa.column("warning_threshold", sa.Integer()),
            sa.column("tool_timeout_seconds", sa.Integer()),
            sa.column("max_tool_rounds", sa.Integer()),
            sa.column("created_at", sa.DateTime()),
            sa.column("updated_at", sa.DateTime()),
        ),
        [
            {
                "id": uuid.uuid4(),
                "singleton_key": "global",
                "default_conversation_token_limit": 500_000,
                "recent_token_budget": 12_000,
                "summary_token_budget": 4_000,
                "output_token_reserve": 4_000,
                "warning_threshold": 80,
                "tool_timeout_seconds": 30,
                "max_tool_rounds": 6,
                "created_at": now,
                "updated_at": now,
            }
        ],
    )


def downgrade() -> None:
    op.drop_table("system_settings")
    op.drop_table("runtime_model_config")
