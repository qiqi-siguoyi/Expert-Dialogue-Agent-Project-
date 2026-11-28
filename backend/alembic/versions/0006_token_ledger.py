"""add conversation token ledger

Revision ID: 0006_token_ledger
Revises: 0005_runtime_model
Create Date: 2026-11-29 03:30:00

"""
import uuid
from datetime import UTC, datetime
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0006_token_ledger"
down_revision: Union[str, None] = "0005_runtime_model"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "conversations",
        sa.Column(
            "token_limit",
            sa.Integer(),
            nullable=False,
            server_default="500000",
        ),
    )
    op.create_table(
        "conversation_usage",
        sa.Column("conversation_id", sa.Uuid(), nullable=False),
        sa.Column(
            "used_input_tokens", sa.Integer(), nullable=False, server_default="0"
        ),
        sa.Column(
            "used_output_tokens", sa.Integer(), nullable=False, server_default="0"
        ),
        sa.Column(
            "used_total_tokens", sa.Integer(), nullable=False, server_default="0"
        ),
        sa.Column(
            "reserved_tokens", sa.Integer(), nullable=False, server_default="0"
        ),
        sa.Column("revision", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(
            ["conversation_id"],
            ["conversations.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("conversation_id"),
    )
    op.create_table(
        "token_usage_events",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("conversation_id", sa.Uuid(), nullable=False),
        sa.Column("agent_id", sa.Uuid(), nullable=True),
        sa.Column("message_id", sa.Uuid(), nullable=True),
        sa.Column("purpose", sa.String(length=40), nullable=False),
        sa.Column(
            "model",
            sa.String(length=40),
            nullable=False,
            server_default="4.1flash",
        ),
        sa.Column("input_tokens", sa.Integer(), nullable=False),
        sa.Column("output_tokens", sa.Integer(), nullable=False),
        sa.Column("total_tokens", sa.Integer(), nullable=False),
        sa.Column("reserved_tokens", sa.Integer(), nullable=False),
        sa.Column("estimated", sa.Boolean(), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(
            ["conversation_id"],
            ["conversations.id"],
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["message_id"],
            ["messages.id"],
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_token_usage_events_agent_created",
        "token_usage_events",
        ["agent_id", "created_at"],
        unique=False,
    )
    op.create_index(
        "ix_token_usage_events_conversation_created",
        "token_usage_events",
        ["conversation_id", "created_at"],
        unique=False,
    )
    op.create_index(
        "ix_token_usage_events_user_created",
        "token_usage_events",
        ["user_id", "created_at"],
        unique=False,
    )
    op.create_index(
        op.f("ix_token_usage_events_agent_id"),
        "token_usage_events",
        ["agent_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_token_usage_events_conversation_id"),
        "token_usage_events",
        ["conversation_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_token_usage_events_purpose"),
        "token_usage_events",
        ["purpose"],
        unique=False,
    )
    op.create_index(
        op.f("ix_token_usage_events_user_id"),
        "token_usage_events",
        ["user_id"],
        unique=False,
    )

    conversations = sa.table(
        "conversations",
        sa.column("id", sa.Uuid()),
    )
    usage = sa.table(
        "conversation_usage",
        sa.column("id", sa.Uuid()),
        sa.column("conversation_id", sa.Uuid()),
        sa.column("used_input_tokens", sa.Integer()),
        sa.column("used_output_tokens", sa.Integer()),
        sa.column("used_total_tokens", sa.Integer()),
        sa.column("reserved_tokens", sa.Integer()),
        sa.column("revision", sa.Integer()),
        sa.column("created_at", sa.DateTime()),
        sa.column("updated_at", sa.DateTime()),
    )
    now = datetime.now(UTC).replace(tzinfo=None)
    conversation_ids = op.get_bind().execute(
        sa.select(conversations.c.id)
    ).scalars().all()
    if conversation_ids:
        op.bulk_insert(
            usage,
            [
                {
                    "id": uuid.uuid4(),
                    "conversation_id": conversation_id,
                    "used_input_tokens": 0,
                    "used_output_tokens": 0,
                    "used_total_tokens": 0,
                    "reserved_tokens": 0,
                    "revision": 0,
                    "created_at": now,
                    "updated_at": now,
                }
                for conversation_id in conversation_ids
            ],
        )


def downgrade() -> None:
    for index_name in (
        "ix_token_usage_events_user_id",
        "ix_token_usage_events_purpose",
        "ix_token_usage_events_conversation_id",
        "ix_token_usage_events_agent_id",
        "ix_token_usage_events_user_created",
        "ix_token_usage_events_conversation_created",
        "ix_token_usage_events_agent_created",
    ):
        op.drop_index(index_name, table_name="token_usage_events")
    op.drop_table("token_usage_events")
    op.drop_table("conversation_usage")
    op.drop_column("conversations", "token_limit")
