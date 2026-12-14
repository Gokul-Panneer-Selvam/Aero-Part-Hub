"""m06 payments: attempts and provider events

Revision ID: 0005
Revises: 0004
Create Date: 2026-12-03
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = '0005'
down_revision = '0004'
branch_labels = None
depends_on = None


def _ts(name, default='now()'):
    return sa.Column(name, sa.DateTime(timezone=True), server_default=sa.text(default) if default else None, nullable=default is None and name == 'paid_at')


def _text(name, nullable=False):
    return sa.Column(name, sa.Text(), nullable=nullable)


def upgrade() -> None:
    op.create_table(
        'payments', _text('id'), _text('order_id'), _text('provider'), _text('provider_order_id'), _text('provider_payment_id', True), sa.Column('amount_paise', sa.BigInteger(), nullable=False),
        _text('currency'), _text('status'), _text('method', True), _text('failure_code', True), _text('failure_message', True), sa.Column('attempt', sa.Integer(), nullable=False),
        _text('review_reason', True), _ts('created_at'), _ts('updated_at'), sa.Column('paid_at', sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("status IN ('created','pending','paid','failed','expired')", name=op.f('ck_payments_status_valid')),
        sa.CheckConstraint('amount_paise > 0', name=op.f('ck_payments_amount_positive')),
        sa.ForeignKeyConstraint(['order_id'], ['orders.id'], name=op.f('fk_payments_order_id_orders'), ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_payments')),
        sa.UniqueConstraint('provider_order_id', name=op.f('uq_payments_provider_order_id')),
        sa.UniqueConstraint('order_id', 'attempt', name='uq_payments_order_attempt'),
    )
    op.create_index('ix_payments_order', 'payments', ['order_id', 'created_at'])
    op.create_index('ix_payments_status_created', 'payments', ['status', 'created_at'])
    op.create_index('ix_payments_provider_payment', 'payments', ['provider_payment_id'])
    op.create_table(
        'payment_events', _text('id'), _text('provider'), _text('event_id'), _text('event_type'), _text('payment_id', True), sa.Column('payload', postgresql.JSONB(), nullable=False), _text('result'),
        _ts('received_at'),
        sa.ForeignKeyConstraint(['payment_id'], ['payments.id'], name=op.f('fk_payment_events_payment_id_payments'), ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_payment_events')),
        sa.UniqueConstraint('provider', 'event_id', name='uq_payment_events_provider_event'),
    )


def downgrade() -> None:
    op.drop_table('payment_events')
    op.drop_table('payments')
