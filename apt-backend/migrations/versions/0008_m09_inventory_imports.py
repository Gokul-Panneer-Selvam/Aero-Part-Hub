"""m09 inventory management and bulk import: incoming purchases, alerts, back-in-stock, imports

Revision ID: 0008
Revises: 0007
Create Date: 2026-12-05
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = '0008'
down_revision = '0007'
branch_labels = None
depends_on = None


def _ts(name, nullable=False, default='now()'):
    return sa.Column(name, sa.DateTime(timezone=True), server_default=sa.text(default) if default else None, nullable=nullable)


def _text(name, nullable=False):
    return sa.Column(name, sa.Text(), nullable=nullable)


def _int(name, nullable=False):
    return sa.Column(name, sa.Integer(), nullable=nullable)


def upgrade() -> None:
    op.create_table(
        'incoming_purchases', _text('id'), _text('product_id'), _int('quantity'), sa.Column('expected_on', sa.Date(), nullable=False), _text('reference', True), _text('supplier', True), _text('status'),
        _text('alert_id', True), _int('received_quantity', True), _ts('received_at', True, None), _text('created_by', True), _ts('created_at'), _int('version'),
        sa.CheckConstraint("status IN ('ordered','received','cancelled')", name=op.f('ck_incoming_purchases_status_valid')),
        sa.CheckConstraint('quantity > 0', name=op.f('ck_incoming_purchases_qty_positive')),
        sa.ForeignKeyConstraint(['product_id'], ['products.id'], name=op.f('fk_incoming_purchases_product_id_products')),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_incoming_purchases')),
    )
    op.create_index('ix_incoming_product_status', 'incoming_purchases', ['product_id', 'status'])
    op.create_table(
        'stock_alerts', _text('id'), _text('product_id'), _text('state'), _int('available_at_open'), _int('threshold_at_open'), _text('incoming_id', True), _ts('opened_at'), _ts('resolved_at', True, None),
        sa.CheckConstraint("state IN ('action_needed','ordered','fulfilled')", name=op.f('ck_stock_alerts_state_valid')),
        sa.ForeignKeyConstraint(['product_id'], ['products.id'], name=op.f('fk_stock_alerts_product_id_products'), ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_stock_alerts')),
    )
    op.create_index('uq_stock_alerts_one_active', 'stock_alerts', ['product_id'], unique=True, postgresql_where=sa.text("state IN ('action_needed','ordered')"))
    op.create_index('ix_stock_alerts_state_opened', 'stock_alerts', ['state', 'opened_at'])
    op.create_table(
        'back_in_stock_subscriptions', _text('id'), _text('product_id'), _text('email'), _ts('created_at'), _ts('notified_at', True, None),
        sa.ForeignKeyConstraint(['product_id'], ['products.id'], name=op.f('fk_back_in_stock_subscriptions_product_id_products'), ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_back_in_stock_subscriptions')),
    )
    op.create_index('uq_back_in_stock_waiting', 'back_in_stock_subscriptions', ['product_id', 'email'], unique=True, postgresql_where=sa.text('notified_at IS NULL'))
    op.create_table(
        'product_imports', _text('id'), _text('status'), sa.Column('rows', postgresql.JSONB(), nullable=False), sa.Column('images', postgresql.JSONB(), nullable=False), sa.Column('warnings', postgresql.JSONB(), nullable=False),
        sa.Column('result', postgresql.JSONB(), nullable=True), _text('created_by', True), _ts('created_at'), _ts('committed_at', True, None),
        sa.CheckConstraint("status IN ('previewed','committed')", name=op.f('ck_product_imports_status_valid')),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_product_imports')),
    )


def downgrade() -> None:
    for table in ('product_imports', 'back_in_stock_subscriptions', 'stock_alerts', 'incoming_purchases'):
        op.drop_table(table)
