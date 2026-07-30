"""initial schema — medicines table

Revision ID: 0001
Revises: 
Create Date: 2026-07-27 09:00:00.000000

This migration creates the medicines table as it existed in the
hand-written init_db(). For databases already created by the old
``Base.metadata.create_all`` flow, run::

    alembic stamp head

to mark this revision as already applied without executing it.
"""
from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op


# revision identifiers, used by Alembic.
revision: str = "0001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "medicines",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("category", sa.String(length=50), nullable=False),
        sa.Column("form", sa.String(length=50), nullable=False, server_default="таблетки"),
        sa.Column("drop_type", sa.String(length=50), nullable=True),
        sa.Column("is_child", sa.Boolean(), nullable=False, server_default=sa.text("0")),
        sa.Column("purpose", sa.Text(), nullable=True),
        sa.Column("expiration_date", sa.Date(), nullable=False),
        sa.Column("opened_date", sa.Date(), nullable=True),
        sa.Column("shelf_life_after_open_days", sa.Integer(), nullable=True),
        sa.Column("quantity", sa.Integer(), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("photo_file_id", sa.String(length=512), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.Column("is_archived", sa.Boolean(), nullable=False, server_default=sa.text("0")),
        sa.PrimaryKeyConstraint("id"),
    )

    # Indexes that match the ORM definition.
    op.create_index("ix_medicines_name", "medicines", ["name"])
    op.create_index("ix_medicines_expiration_date", "medicines", ["expiration_date"])


def downgrade() -> None:
    op.drop_index("ix_medicines_expiration_date", table_name="medicines")
    op.drop_index("ix_medicines_name", table_name="medicines")
    op.drop_table("medicines")
