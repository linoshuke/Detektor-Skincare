"""add llm call key id and retry after for key rotation

Revision ID: 0006_add_llm_call_key_id
Revises: 0005_add_ocr_quota_and_compression
"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa

revision = "0006_add_llm_call_key_id"
down_revision = "0005_add_ocr_quota_and_compression"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("llm_calls", sa.Column("key_id", sa.String(length=32), nullable=False, server_default=""))
    op.add_column("llm_calls", sa.Column("retry_after_s", sa.Integer(), nullable=True))
    op.create_index("ix_llm_calls_key_day", "llm_calls", ["key_id", "day"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_llm_calls_key_day", table_name="llm_calls")
    op.drop_column("llm_calls", "retry_after_s")
    op.drop_column("llm_calls", "key_id")
