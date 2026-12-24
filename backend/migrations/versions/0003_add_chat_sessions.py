"""add chat sessions

Revision ID: 0003_add_chat_sessions
Revises: 0002_add_ocr_scans
"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa

revision = "0003_add_chat_sessions"
down_revision = "0002_add_ocr_scans"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "chat_sessions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.String(length=128), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_chat_sessions_user_id"), "chat_sessions", ["user_id"], unique=False)
    op.create_index(op.f("ix_chat_sessions_created_at"), "chat_sessions", ["created_at"], unique=False)
    op.create_index("ix_chat_sessions_user_updated", "chat_sessions", ["user_id", "updated_at", "id"], unique=False)
    # Batch mode recreates the table on SQLite; on Postgres it emits plain ALTERs.
    with op.batch_alter_table("checks") as batch_op:
        batch_op.add_column(sa.Column("session_id", sa.Uuid(), nullable=True))
        batch_op.add_column(sa.Column("context_check_id", sa.Uuid(), nullable=True))
        batch_op.create_foreign_key(
            "fk_checks_session_id", "chat_sessions", ["session_id"], ["id"], ondelete="SET NULL"
        )
        batch_op.create_foreign_key(
            "fk_checks_context_check_id", "checks", ["context_check_id"], ["id"], ondelete="SET NULL"
        )
        batch_op.create_index(op.f("ix_checks_session_id"), ["session_id"], unique=False)
        batch_op.create_index(op.f("ix_checks_context_check_id"), ["context_check_id"], unique=False)


def downgrade() -> None:
    with op.batch_alter_table("checks") as batch_op:
        batch_op.drop_index(op.f("ix_checks_context_check_id"))
        batch_op.drop_index(op.f("ix_checks_session_id"))
        batch_op.drop_constraint("fk_checks_context_check_id", type_="foreignkey")
        batch_op.drop_constraint("fk_checks_session_id", type_="foreignkey")
        batch_op.drop_column("context_check_id")
        batch_op.drop_column("session_id")
    op.drop_index("ix_chat_sessions_user_updated", table_name="chat_sessions")
    op.drop_index(op.f("ix_chat_sessions_created_at"), table_name="chat_sessions")
    op.drop_index(op.f("ix_chat_sessions_user_id"), table_name="chat_sessions")
    op.drop_table("chat_sessions")
