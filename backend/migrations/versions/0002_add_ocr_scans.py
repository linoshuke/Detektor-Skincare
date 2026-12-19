"""add OCR scans

Revision ID: 0002_add_ocr_scans
Revises: 0001_init_api_tables
"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

revision = "0002_add_ocr_scans"
down_revision = "0001_init_api_tables"
branch_labels = None
depends_on = None

JSONType = sa.JSON().with_variant(JSONB, "postgresql")


def upgrade() -> None:
    op.create_table(
        "ocr_scans",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.String(length=128), nullable=False),
        sa.Column("check_id", sa.Uuid(), nullable=True),
        sa.Column("storage_path", sa.Text(), nullable=False),
        sa.Column("media_type", sa.String(length=64), nullable=False),
        sa.Column("sha256", sa.String(length=64), nullable=False),
        sa.Column("ocr_text", sa.Text(), nullable=False),
        sa.Column("extracted", JSONType, nullable=False),
        sa.Column("corrections", JSONType, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["check_id"], ["checks.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_ocr_scans_user_id"), "ocr_scans", ["user_id"], unique=False)
    op.create_index(op.f("ix_ocr_scans_check_id"), "ocr_scans", ["check_id"], unique=False)
    op.create_index(op.f("ix_ocr_scans_created_at"), "ocr_scans", ["created_at"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_ocr_scans_created_at"), table_name="ocr_scans")
    op.drop_index(op.f("ix_ocr_scans_check_id"), table_name="ocr_scans")
    op.drop_index(op.f("ix_ocr_scans_user_id"), table_name="ocr_scans")
    op.drop_table("ocr_scans")
