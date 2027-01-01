"""add atomic event counter to checks

Revision ID: 0007_add_check_event_seq
Revises: 0006_add_llm_call_key_id
"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa

revision = "0007_add_check_event_seq"
down_revision = "0006_add_llm_call_key_id"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "checks",
        sa.Column("event_seq", sa.Integer(), nullable=False, server_default="0"),
    )
    op.execute(
        sa.text(
            """
            UPDATE checks
            SET event_seq = COALESCE(
                (SELECT MAX(seq) FROM check_events WHERE check_events.check_id = checks.id),
                0
            )
            """
        )
    )


def downgrade() -> None:
    op.drop_column("checks", "event_seq")
