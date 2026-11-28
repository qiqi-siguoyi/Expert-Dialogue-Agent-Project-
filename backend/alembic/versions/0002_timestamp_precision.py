"""increase timestamp precision

Revision ID: 0002_timestamp_precision
Revises: 5ab41a52c366
Create Date: 2026-11-29 01:48:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.mysql import DATETIME as MySQLDateTime


revision: str = "0002_timestamp_precision"
down_revision: Union[str, None] = "5ab41a52c366"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    for table_name in (
        "users",
        "conversations",
        "messages",
        "attachments",
        "document_chunks",
    ):
        op.alter_column(
            table_name,
            "created_at",
            existing_type=sa.DateTime(),
            type_=MySQLDateTime(fsp=6),
            existing_nullable=False,
        )
        op.alter_column(
            table_name,
            "updated_at",
            existing_type=sa.DateTime(),
            type_=MySQLDateTime(fsp=6),
            existing_nullable=False,
        )
    op.alter_column(
        "conversations",
        "last_message_at",
        existing_type=sa.DateTime(),
        type_=MySQLDateTime(fsp=6),
        existing_nullable=True,
    )


def downgrade() -> None:
    op.alter_column(
        "conversations",
        "last_message_at",
        existing_type=MySQLDateTime(fsp=6),
        type_=sa.DateTime(),
        existing_nullable=True,
    )
    for table_name in (
        "users",
        "conversations",
        "messages",
        "attachments",
        "document_chunks",
    ):
        op.alter_column(
            table_name,
            "updated_at",
            existing_type=MySQLDateTime(fsp=6),
            type_=sa.DateTime(),
            existing_nullable=False,
        )
        op.alter_column(
            table_name,
            "created_at",
            existing_type=MySQLDateTime(fsp=6),
            type_=sa.DateTime(),
            existing_nullable=False,
        )
