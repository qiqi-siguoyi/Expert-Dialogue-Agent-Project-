"""add agents and resource registry

Revision ID: 0008_agents_resources
Revises: 0007_conversation_memory
Create Date: 2026-11-29 03:50:00

"""
import uuid
from datetime import UTC, datetime
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

from app.models.agent import DEFAULT_AGENT_ID


revision: str = "0008_agents_resources"
down_revision: Union[str, None] = "0007_conversation_memory"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "agents",
        sa.Column("kind", sa.String(length=16), nullable=False),
        sa.Column("name", sa.String(length=80), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("system_prompt", sa.Text(), nullable=False),
        sa.Column("is_enabled", sa.Boolean(), nullable=False),
        sa.Column("owner_id", sa.Uuid(), nullable=True),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(
            ["owner_id"],
            ["users.id"],
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("name"),
    )
    op.create_index(
        op.f("ix_agents_kind"), "agents", ["kind"], unique=False
    )
    op.create_index(
        op.f("ix_agents_is_enabled"),
        "agents",
        ["is_enabled"],
        unique=False,
    )
    op.create_table(
        "agent_assignments",
        sa.Column("agent_id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("assigned_by_id", sa.Uuid(), nullable=True),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(
            ["agent_id"], ["agents.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["assigned_by_id"], ["users.id"], ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "agent_id", "user_id", name="uq_agent_assignment"
        ),
    )
    op.create_index(
        op.f("ix_agent_assignments_agent_id"),
        "agent_assignments",
        ["agent_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_agent_assignments_user_id"),
        "agent_assignments",
        ["user_id"],
        unique=False,
    )
    op.create_table(
        "skills",
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("instructions", sa.Text(), nullable=False),
        sa.Column("is_enabled", sa.Boolean(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("name"),
    )
    op.create_table(
        "builtin_tools",
        sa.Column("identifier", sa.String(length=80), nullable=False),
        sa.Column("display_name", sa.String(length=100), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("input_schema", sa.JSON(), nullable=False),
        sa.Column("is_enabled", sa.Boolean(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("identifier"),
    )
    op.create_table(
        "mcp_servers",
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("url", sa.String(length=1024), nullable=False),
        sa.Column("auth_token_ciphertext", sa.Text(), nullable=True),
        sa.Column("auth_token_hint", sa.String(length=24), nullable=True),
        sa.Column("is_enabled", sa.Boolean(), nullable=False),
        sa.Column("last_test_status", sa.String(length=24), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("name"),
    )
    op.create_table(
        "mcp_tools",
        sa.Column("server_id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("input_schema", sa.JSON(), nullable=False),
        sa.Column("risk_level", sa.String(length=24), nullable=False),
        sa.Column("is_enabled", sa.Boolean(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(
            ["server_id"], ["mcp_servers.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "server_id", "name", name="uq_mcp_server_tool"
        ),
    )
    op.create_index(
        op.f("ix_mcp_tools_server_id"),
        "mcp_tools",
        ["server_id"],
        unique=False,
    )
    op.create_table(
        "agent_tools",
        sa.Column("agent_id", sa.Uuid(), nullable=False),
        sa.Column("tool_id", sa.Uuid(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(
            ["agent_id"], ["agents.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["tool_id"], ["builtin_tools.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("agent_id", "tool_id", name="uq_agent_tool"),
    )
    op.create_index(
        op.f("ix_agent_tools_agent_id"),
        "agent_tools",
        ["agent_id"],
        unique=False,
    )
    op.create_table(
        "agent_skills",
        sa.Column("agent_id", sa.Uuid(), nullable=False),
        sa.Column("skill_id", sa.Uuid(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(
            ["agent_id"], ["agents.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["skill_id"], ["skills.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("agent_id", "skill_id", name="uq_agent_skill"),
    )
    op.create_index(
        op.f("ix_agent_skills_agent_id"),
        "agent_skills",
        ["agent_id"],
        unique=False,
    )
    op.create_table(
        "agent_mcp_tools",
        sa.Column("agent_id", sa.Uuid(), nullable=False),
        sa.Column("mcp_tool_id", sa.Uuid(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(
            ["agent_id"], ["agents.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["mcp_tool_id"], ["mcp_tools.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "agent_id", "mcp_tool_id", name="uq_agent_mcp_tool"
        ),
    )
    op.create_index(
        op.f("ix_agent_mcp_tools_agent_id"),
        "agent_mcp_tools",
        ["agent_id"],
        unique=False,
    )

    now = datetime.now(UTC).replace(tzinfo=None)
    op.bulk_insert(
        sa.table(
            "agents",
            sa.column("id", sa.Uuid()),
            sa.column("kind", sa.String()),
            sa.column("name", sa.String()),
            sa.column("description", sa.Text()),
            sa.column("system_prompt", sa.Text()),
            sa.column("is_enabled", sa.Boolean()),
            sa.column("created_at", sa.DateTime()),
            sa.column("updated_at", sa.DateTime()),
        ),
        [
            {
                "id": DEFAULT_AGENT_ID,
                "kind": "default",
                "name": "琦琦",
                "description": "XIAOWEI 的温暖默认助手",
                "system_prompt": "你叫琦琦，请温柔、准确、清晰地帮助用户。",
                "is_enabled": True,
                "created_at": now,
                "updated_at": now,
            }
        ],
    )
    tool_id = uuid.uuid4()
    op.bulk_insert(
        sa.table(
            "builtin_tools",
            sa.column("id", sa.Uuid()),
            sa.column("identifier", sa.String()),
            sa.column("display_name", sa.String()),
            sa.column("description", sa.Text()),
            sa.column("input_schema", sa.JSON()),
            sa.column("is_enabled", sa.Boolean()),
            sa.column("created_at", sa.DateTime()),
            sa.column("updated_at", sa.DateTime()),
        ),
        [
            {
                "id": tool_id,
                "identifier": "document_search",
                "display_name": "文档检索",
                "description": "检索当前会话中已索引的附件片段。",
                "input_schema": {
                    "type": "object",
                    "properties": {
                        "query": {"type": "string"},
                        "top_k": {
                            "type": "integer",
                            "minimum": 1,
                            "maximum": 6,
                        },
                    },
                    "required": ["query"],
                },
                "is_enabled": True,
                "created_at": now,
                "updated_at": now,
            }
        ],
    )
    op.bulk_insert(
        sa.table(
            "agent_tools",
            sa.column("id", sa.Uuid()),
            sa.column("agent_id", sa.Uuid()),
            sa.column("tool_id", sa.Uuid()),
            sa.column("created_at", sa.DateTime()),
            sa.column("updated_at", sa.DateTime()),
        ),
        [
            {
                "id": uuid.uuid4(),
                "agent_id": DEFAULT_AGENT_ID,
                "tool_id": tool_id,
                "created_at": now,
                "updated_at": now,
            }
        ],
    )
    op.add_column("conversations", sa.Column("agent_id", sa.Uuid(), nullable=True))
    op.execute(
        sa.text(
            "UPDATE conversations "
            "SET agent_id = '00000000000000000000000000000041' "
            "WHERE agent_id IS NULL"
        )
    )
    op.alter_column(
        "conversations",
        "agent_id",
        existing_type=sa.Uuid(),
        nullable=False,
    )
    op.create_foreign_key(
        "fk_conversations_agent_id",
        "conversations",
        "agents",
        ["agent_id"],
        ["id"],
        ondelete="RESTRICT",
    )
    op.create_index(
        op.f("ix_conversations_agent_id"),
        "conversations",
        ["agent_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        op.f("ix_conversations_agent_id"),
        table_name="conversations",
    )
    op.drop_constraint(
        "fk_conversations_agent_id",
        "conversations",
        type_="foreignkey",
    )
    op.drop_column("conversations", "agent_id")
    for table_name in (
        "agent_mcp_tools",
        "agent_skills",
        "agent_tools",
        "mcp_tools",
        "mcp_servers",
        "builtin_tools",
        "skills",
        "agent_assignments",
        "agents",
    ):
        op.drop_table(table_name)
