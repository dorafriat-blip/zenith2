"""initial_schema

Revision ID: 0001
Revises:
Create Date: 2026-05-01 00:00:00.000000
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = '0001'
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        'adapters',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('name', sa.String(255), nullable=False),
        sa.Column('type', sa.String(64), nullable=False),
        sa.Column('state', sa.String(32), nullable=False, server_default='disconnected'),
        sa.Column('container_name', sa.String(255), nullable=True),
        sa.Column('endpoint', sa.String(512), nullable=False),
        sa.Column('metrics_endpoint', sa.String(512), nullable=True),
        sa.Column('health_score', sa.Float(), nullable=False, server_default='0.0'),
        sa.Column('error_count', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('last_error', sa.Text(), nullable=True),
        sa.Column('circuit_breaker_state', sa.String(32), nullable=False, server_default='closed'),
        sa.Column('reconcile_interval_seconds', sa.Integer(), nullable=False, server_default='300'),
        sa.Column('last_reconcile_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('config_secret_ref', sa.String(512), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('name'),
    )
    op.create_table(
        'entities',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('type', sa.String(64), nullable=False),
        sa.Column('external_id', sa.String(512), nullable=False),
        sa.Column('source_adapter_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('name', sa.String(512), nullable=False),
        sa.Column('status', sa.String(32), nullable=False, server_default='unknown'),
        sa.Column('desired_state', postgresql.JSONB(), nullable=True),
        sa.Column('metadata', postgresql.JSONB(), nullable=False, server_default='{}'),
        sa.Column('tags', postgresql.JSONB(), nullable=False, server_default='[]'),
        sa.Column('user_tags', postgresql.JSONB(), nullable=False, server_default='[]'),
        sa.Column('type_data', postgresql.JSONB(), nullable=False, server_default='{}'),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('last_seen_at', sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(['source_adapter_id'], ['adapters.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_entities_type', 'entities', ['type'])
    op.create_index('ix_entities_source_adapter_id', 'entities', ['source_adapter_id'])
    op.create_index(
        'uq_entity_adapter_external',
        'entities', ['source_adapter_id', 'external_id'],
        unique=True,
    )
    op.create_table(
        'operations',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('type', sa.String(128), nullable=False),
        sa.Column('target_entity_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('target_adapter_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('parameters', postgresql.JSONB(), nullable=False, server_default='{}'),
        sa.Column('requested_by', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('reason', sa.Text(), nullable=True),
        sa.Column('idempotency_key', sa.String(255), nullable=False),
        sa.Column('status', sa.String(32), nullable=False, server_default='pending'),
        sa.Column('result', postgresql.JSONB(), nullable=True),
        sa.Column('error_message', sa.Text(), nullable=True),
        sa.Column('retry_count', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('started_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('completed_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('duration_ms', sa.Integer(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('idempotency_key'),
    )


def downgrade() -> None:
    op.drop_table('operations')
    op.drop_index('uq_entity_adapter_external', table_name='entities')
    op.drop_index('ix_entities_source_adapter_id', table_name='entities')
    op.drop_index('ix_entities_type', table_name='entities')
    op.drop_table('entities')
    op.drop_table('adapters')
