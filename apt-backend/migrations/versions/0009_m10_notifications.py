"""m10 notifications and messaging: outbox columns, consent, suppression, devices, broadcasts

Revision ID: 0009
Revises: 0008
Create Date: 2026-12-06
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = '0009'
down_revision = '0008'
branch_labels = None
depends_on = None


def _ts(name, nullable=False, default='now()'):
    return sa.Column(name, sa.DateTime(timezone=True), server_default=sa.text(default) if default else None, nullable=nullable)


def _text(name, nullable=False):
    return sa.Column(name, sa.Text(), nullable=nullable)


def upgrade() -> None:
    op.add_column('notifications', sa.Column('category', sa.Text(), nullable=False, server_default='transactional'))
    op.add_column('notifications', _text('customer_id', True))
    op.add_column('notifications', _text('broadcast_id', True))
    for col in ('next_attempt_at', 'delivered_at', 'opened_at', 'clicked_at', 'bounced_at'):
        op.add_column('notifications', _ts(col, True, None))
    op.create_index('ix_notifications_broadcast', 'notifications', ['broadcast_id', 'status'])
    op.create_index('uq_notifications_broadcast_recipient', 'notifications', ['broadcast_id', 'customer_id', 'channel'], unique=True, postgresql_where=sa.text('broadcast_id IS NOT NULL'))
    op.create_index('ix_notifications_provider_message', 'notifications', ['provider_message_id'])
    op.create_table(
        'notification_preferences', _text('customer_id'), sa.Column('marketing_email', sa.Boolean(), nullable=False), sa.Column('marketing_push', sa.Boolean(), nullable=False),
        sa.Column('marketing_whatsapp', sa.Boolean(), nullable=False), _ts('updated_at'), sa.PrimaryKeyConstraint('customer_id', name=op.f('pk_notification_preferences')),
    )
    op.create_table(
        'consent_events', _text('id'), _text('customer_id'), _text('channel'), sa.Column('granted', sa.Boolean(), nullable=False), _text('source'), _ts('at', False, 'clock_timestamp()'),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_consent_events')),
    )
    op.create_index('ix_consent_customer', 'consent_events', ['customer_id', 'at'])
    op.create_table('email_suppressions', _text('email'), _text('reason'), _ts('created_at'), sa.PrimaryKeyConstraint('email', name=op.f('pk_email_suppressions')))
    op.create_table(
        'push_devices', _text('id'), _text('owner_type'), _text('owner_id'), _text('token'), _text('platform'), sa.Column('active', sa.Boolean(), nullable=False), _ts('created_at'), _ts('last_seen_at'),
        sa.CheckConstraint("owner_type IN ('customer','staff')", name=op.f('ck_push_devices_owner_type_valid')),
        sa.CheckConstraint("platform IN ('ios','android','web')", name=op.f('ck_push_devices_platform_valid')),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_push_devices')), sa.UniqueConstraint('token', name=op.f('uq_push_devices_token')),
    )
    op.create_index('ix_push_devices_owner', 'push_devices', ['owner_type', 'owner_id', 'active'])
    op.create_table(
        'broadcasts', _text('id'), _text('title'), _text('subject'), _text('message'), _text('cta_url'), sa.Column('details', postgresql.JSONB(), nullable=False), _text('valid_until', True),
        sa.Column('channels', postgresql.JSONB(), nullable=False), sa.Column('audience', postgresql.JSONB(), nullable=False), _text('deal_id', True), _text('coupon_id', True), _text('status'),
        _ts('scheduled_for', True, None), sa.Column('audience_size', sa.Integer(), nullable=False), _text('created_by', True), _text('idempotency_key', True), _ts('created_at'), _ts('sent_at', True, None), _ts('cancelled_at', True, None),
        sa.CheckConstraint("status IN ('scheduled','sent','cancelled')", name=op.f('ck_broadcasts_status_valid')),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_broadcasts')), sa.UniqueConstraint('idempotency_key', name=op.f('uq_broadcasts_idempotency_key')),
    )
    op.create_index('ix_broadcasts_due', 'broadcasts', ['status', 'scheduled_for'])
    op.create_index('ix_broadcasts_created', 'broadcasts', ['created_at'])


def downgrade() -> None:
    for table in ('broadcasts', 'push_devices', 'email_suppressions', 'consent_events', 'notification_preferences'):
        op.drop_table(table)
    op.drop_index('ix_notifications_provider_message', table_name='notifications')
    op.drop_index('uq_notifications_broadcast_recipient', table_name='notifications', postgresql_where=sa.text('broadcast_id IS NOT NULL'))
    op.drop_index('ix_notifications_broadcast', table_name='notifications')
    for col in ('bounced_at', 'clicked_at', 'opened_at', 'delivered_at', 'next_attempt_at', 'broadcast_id', 'customer_id', 'category'):
        op.drop_column('notifications', col)
