"""add claimed guest uids

Revision ID: 0004_add_claimed_guest_uids
Revises: 0003_add_chat_sessions
"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa

revision = "0004_add_claimed_guest_uids"
down_revision = "0003_add_chat_sessions"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "claimed_guest_uids",
        sa.Column("guest_uid", sa.String(length=128), nullable=False),
        sa.Column("account_uid", sa.String(length=128), nullable=False),
        sa.Column("claimed_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("guest_uid"),
    )
    op.create_index(op.f("ix_claimed_guest_uids_account_uid"), "claimed_guest_uids", ["account_uid"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_claimed_guest_uids_account_uid"), table_name="claimed_guest_uids")
    op.drop_table("claimed_guest_uids")
