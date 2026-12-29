"""add OCR upload quota index and compression metadata

Revision ID: 0005_add_ocr_quota_and_compression
Revises: 0004_add_claimed_guest_uids
"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa

revision = "0005_add_ocr_quota_and_compression"
down_revision = "0004_add_claimed_guest_uids"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("ocr_scans", sa.Column("original_bytes", sa.Integer(), nullable=False, server_default="0"))
    op.add_column("ocr_scans", sa.Column("stored_bytes", sa.Integer(), nullable=False, server_default="0"))
    op.add_column("ocr_scans", sa.Column("width", sa.Integer(), nullable=False, server_default="0"))
    op.add_column("ocr_scans", sa.Column("height", sa.Integer(), nullable=False, server_default="0"))
    op.create_index(op.f("ix_ocr_scans_user_created"), "ocr_scans", ["user_id", "created_at"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_ocr_scans_user_created"), table_name="ocr_scans")
    op.drop_column("ocr_scans", "height")
    op.drop_column("ocr_scans", "width")
    op.drop_column("ocr_scans", "stored_bytes")
    op.drop_column("ocr_scans", "original_bytes")
