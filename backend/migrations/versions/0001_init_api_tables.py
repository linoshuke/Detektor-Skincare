"""init api tables

Revision ID: 0001_init_api_tables
Revises: 
Create Date: 2026-12-18 14:33:20

"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

JSONType = sa.JSON().with_variant(JSONB, "postgresql")


# revision identifiers, used by Alembic.
revision = '0001_init_api_tables'
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        'checks',
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('user_id', sa.String(length=128), nullable=True),
        sa.Column('status', sa.String(length=32), nullable=False),
        sa.Column('query', sa.Text(), nullable=False),
        sa.Column('normalized_query', sa.Text(), nullable=True),
        sa.Column('intents', JSONType, nullable=False),
        sa.Column('entities', JSONType, nullable=False),
        sa.Column('user_data', JSONType, nullable=False),
        sa.Column('report', JSONType, nullable=True),
        sa.Column('verdict', JSONType, nullable=True),
        sa.Column('missing_data', JSONType, nullable=False),
        sa.Column('hitl', JSONType, nullable=True),
        sa.Column('error', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('completed_at', sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(op.f('ix_checks_created_at'), 'checks', ['created_at'], unique=False)
    op.create_index(op.f('ix_checks_status'), 'checks', ['status'], unique=False)
    op.create_index(op.f('ix_checks_updated_at'), 'checks', ['updated_at'], unique=False)
    op.create_index(op.f('ix_checks_user_id'), 'checks', ['user_id'], unique=False)

    op.create_table(
        'external_cache',
        sa.Column('key', sa.String(length=512), nullable=False),
        sa.Column('ts', sa.Float(), nullable=False),
        sa.Column('value', JSONType, nullable=False),
        sa.PrimaryKeyConstraint('key'),
    )
    op.create_index(op.f('ix_external_cache_ts'), 'external_cache', ['ts'], unique=False)

    op.create_table(
        'llm_calls',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('ts', sa.Float(), nullable=False),
        sa.Column('day', sa.String(length=10), nullable=False),
        sa.Column('model', sa.String(length=128), nullable=False),
        sa.Column('kind', sa.String(length=64), nullable=False),
        sa.Column('prompt_tokens', sa.Integer(), nullable=False),
        sa.Column('output_tokens', sa.Integer(), nullable=False),
        sa.Column('total_tokens', sa.Integer(), nullable=False),
        sa.Column('status', sa.String(length=32), nullable=False),
        sa.Column('latency_ms', sa.Integer(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(op.f('ix_llm_calls_day'), 'llm_calls', ['day'], unique=False)
    op.create_index('ix_llm_calls_day_status', 'llm_calls', ['day', 'status'], unique=False)
    op.create_index(op.f('ix_llm_calls_status'), 'llm_calls', ['status'], unique=False)
    op.create_index(op.f('ix_llm_calls_ts'), 'llm_calls', ['ts'], unique=False)
    op.create_index('ix_llm_calls_ts_status', 'llm_calls', ['ts', 'status'], unique=False)

    op.create_table(
        'rate_limit_buckets',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('subject', sa.String(length=256), nullable=False),
        sa.Column('scope', sa.String(length=64), nullable=False),
        sa.Column('window_start', sa.DateTime(timezone=True), nullable=False),
        sa.Column('window_seconds', sa.Integer(), nullable=False),
        sa.Column('count', sa.Integer(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('subject', 'scope', 'window_start', name='uq_rate_limit_bucket'),
    )
    op.create_index(op.f('ix_rate_limit_buckets_scope'), 'rate_limit_buckets', ['scope'], unique=False)
    op.create_index(op.f('ix_rate_limit_buckets_subject'), 'rate_limit_buckets', ['subject'], unique=False)
    op.create_index(op.f('ix_rate_limit_buckets_window_start'), 'rate_limit_buckets', ['window_start'], unique=False)

    op.create_table(
        'check_events',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('check_id', sa.Uuid(), nullable=False),
        sa.Column('seq', sa.Integer(), nullable=False),
        sa.Column('event_type', sa.String(length=64), nullable=False),
        sa.Column('payload', JSONType, nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(['check_id'], ['checks.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('check_id', 'seq', name='uq_check_events_check_seq'),
    )
    op.create_index(op.f('ix_check_events_check_id'), 'check_events', ['check_id'], unique=False)
    op.create_index(op.f('ix_check_events_created_at'), 'check_events', ['created_at'], unique=False)
    op.create_index(op.f('ix_check_events_event_type'), 'check_events', ['event_type'], unique=False)


def downgrade() -> None:
    op.drop_index(op.f('ix_check_events_event_type'), table_name='check_events')
    op.drop_index(op.f('ix_check_events_created_at'), table_name='check_events')
    op.drop_index(op.f('ix_check_events_check_id'), table_name='check_events')
    op.drop_table('check_events')

    op.drop_index(op.f('ix_rate_limit_buckets_window_start'), table_name='rate_limit_buckets')
    op.drop_index(op.f('ix_rate_limit_buckets_subject'), table_name='rate_limit_buckets')
    op.drop_index(op.f('ix_rate_limit_buckets_scope'), table_name='rate_limit_buckets')
    op.drop_table('rate_limit_buckets')

    op.drop_index('ix_llm_calls_ts_status', table_name='llm_calls')
    op.drop_index(op.f('ix_llm_calls_ts'), table_name='llm_calls')
    op.drop_index(op.f('ix_llm_calls_status'), table_name='llm_calls')
    op.drop_index('ix_llm_calls_day_status', table_name='llm_calls')
    op.drop_index(op.f('ix_llm_calls_day'), table_name='llm_calls')
    op.drop_table('llm_calls')

    op.drop_index(op.f('ix_external_cache_ts'), table_name='external_cache')
    op.drop_table('external_cache')

    op.drop_index(op.f('ix_checks_user_id'), table_name='checks')
    op.drop_index(op.f('ix_checks_updated_at'), table_name='checks')
    op.drop_index(op.f('ix_checks_status'), table_name='checks')
    op.drop_index(op.f('ix_checks_created_at'), table_name='checks')
    op.drop_table('checks')

