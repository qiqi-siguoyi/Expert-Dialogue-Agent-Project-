"""add tool invocations

Revision ID: 0009_tool_invocations
Revises: 0008_agents_resources
Create Date: 2026-11-29 04:05:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0009_tool_invocations"
down_revision: Union[str, None] = "0008_agents_resources"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "tool_invocations",
        sa.Column("conversation_id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("agent_id", sa.Uuid(), nullable=False),
        sa.Column("confirmation_id", sa.Uuid(), nullable=True),
        sa.Column("tool_name", sa.String(length=160), nullable=False),
        sa.Column("arguments_summary", sa.JSON(), nullable=False),
        sa.Column("risk_level", sa.String(length=24), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("result_excerpt", sa.Text(), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(
            ["agent_id"], ["agents.id"], ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["conversation_id"],
            ["conversations.id"],
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("confirmation_id"),
    )
    op.create_index(
        op.f("ix_tool_invocations_agent_id"),
        "tool_invocations",
        ["agent_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_tool_invocations_confirmation_id"),
        "tool_invocations",
        ["confirmation_id"],
        unique=True,
    )
    op.create_index(
        op.f("ix_tool_invocations_conversation_id"),
        "tool_invocations",
        ["conversation_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_tool_invocations_status"),
        "tool_invocations",
        ["status"],
        unique=False,
    )
    op.create_index(
        op.f("ix_tool_invocations_user_id"),
        "tool_invocations",
        ["user_id"],
        unique=False,
    )


def downgrade() -> None:
    for index in (
        "ix_tool_invocations_user_id",
        "ix_tool_invocations_status",
        "ix_tool_invocations_conversation_id",
        "ix_tool_invocations_confirmation_id",
        "ix_tool_invocations_agent_id",
    ):
        op.drop_index(op.f(index), table_name="tool_invocations")
    op.drop_table("tool_invocations")
