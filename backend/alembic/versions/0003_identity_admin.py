"""add user identity and administration fields

Revision ID: 0003_identity_admin
Revises: 0002_timestamp_precision
Create Date: 2026-11-29 03:00:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0003_identity_admin"
down_revision: Union[str, None] = "0002_timestamp_precision"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column(
            "role",
            sa.String(length=16),
            nullable=False,
            server_default="user",
        ),
    )
    op.add_column(
        "users",
        sa.Column(
            "status",
            sa.String(length=16),
            nullable=False,
            server_default="active",
        ),
    )
    op.add_column(
        "users",
        sa.Column("status_reason", sa.Text(), nullable=True),
    )
    op.add_column(
        "users",
        sa.Column("reviewed_by_id", sa.Uuid(), nullable=True),
    )
    op.add_column(
        "users",
        sa.Column("reviewed_at", sa.DateTime(), nullable=True),
    )
    op.add_column(
        "users",
        sa.Column("last_login_at", sa.DateTime(), nullable=True),
    )
    op.create_foreign_key(
        "fk_users_reviewed_by_id",
        "users",
        "users",
        ["reviewed_by_id"],
        ["id"],
        ondelete="SET NULL",
    )


def downgrade() -> None:
    op.drop_constraint(
        "fk_users_reviewed_by_id",
        "users",
        type_="foreignkey",
    )
    op.drop_column("users", "last_login_at")
    op.drop_column("users", "reviewed_at")
    op.drop_column("users", "reviewed_by_id")
    op.drop_column("users", "status_reason")
    op.drop_column("users", "status")
    op.drop_column("users", "role")
