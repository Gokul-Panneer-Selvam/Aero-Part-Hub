"""m05 order management: timeline, notes, invoices, shipments, replacements

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-01
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = '0004'
down_revision = '0003'
branch_labels = None
depends_on = None


def _ts(name, nullable=False, default='now()'):
    return sa.Column(name, sa.DateTime(timezone=True), server_default=sa.text(default) if default else None, nullable=nullable)


def _text(name, nullable=False):
    return sa.Column(name, sa.Text(), nullable=nullable)


def upgrade() -> None:
    op.execute('CREATE SEQUENCE IF NOT EXISTS replacement_reference_seq START 1001')

    op.add_column('orders', sa.Column('kind', sa.Text(), nullable=False, server_default='sale'))
    op.add_column('orders', _text('replaces_order_id', True))
    for col in ('paid_at', 'delivered_at', 'cancelled_at'):
        op.add_column('orders', _ts(col, True, None))
    op.create_foreign_key(op.f('fk_orders_replaces_order_id_orders'), 'orders', 'orders', ['replaces_order_id'], ['id'])
    op.create_check_constraint(op.f('ck_orders_kind_valid'), 'orders', "kind IN ('sale','replacement')")
    op.drop_constraint(op.f('ck_orders_payment_status_valid'), 'orders', type_='check')
    op.create_check_constraint(op.f('ck_orders_payment_status_valid'), 'orders', "payment_status IN ('pending','paid','failed','expired','not_required')")

    op.drop_constraint(op.f('ck_stock_reservations_state_valid'), 'stock_reservations', type_='check')
    op.create_check_constraint(op.f('ck_stock_reservations_state_valid'), 'stock_reservations', "state IN ('held','committed','dispatched','released')")

    op.create_table(
        'order_events', _text('id'), _text('order_id'), _text('from_status', True), _text('to_status'), _text('actor_type'), _text('actor_id', True), _text('actor_name', True), _text('note'),
        _ts('at', default='clock_timestamp()'),
        sa.ForeignKeyConstraint(['order_id'], ['orders.id'], name=op.f('fk_order_events_order_id_orders'), ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_order_events')),
    )
    op.create_index('ix_order_events_order', 'order_events', ['order_id', 'at'])

    op.create_table(
        'order_notes', _text('id'), _text('order_id'), _text('staff_id'), _text('staff_name'), _text('body'), _ts('created_at', default='clock_timestamp()'),
        sa.ForeignKeyConstraint(['order_id'], ['orders.id'], name=op.f('fk_order_notes_order_id_orders'), ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_order_notes')),
    )
    op.create_index('ix_order_notes_order', 'order_notes', ['order_id'])

    op.create_table(
        'invoice_counters', _text('financial_year'), sa.Column('last_number', sa.Integer(), nullable=False),
        sa.PrimaryKeyConstraint('financial_year', name=op.f('pk_invoice_counters')),
    )
    op.create_table(
        'invoices', _text('id'), _text('number'), _text('order_id'), _text('financial_year'), sa.Column('total_paise', sa.BigInteger(), nullable=False),
        sa.Column('snapshot', postgresql.JSONB(), nullable=False), _ts('issued_at', default=None),
        sa.ForeignKeyConstraint(['order_id'], ['orders.id'], name=op.f('fk_invoices_order_id_orders')),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_invoices')),
        sa.UniqueConstraint('number', name=op.f('uq_invoices_number')),
        sa.UniqueConstraint('order_id', name=op.f('uq_invoices_order_id')),
    )

    op.create_table(
        'shipments', _text('id'), _text('order_id'), _text('kind'), _text('replacement_id', True), _text('carrier'), _text('awb'), _text('tracking_url', True), _text('status'),
        _text('created_by', True), _ts('created_at'),
        sa.CheckConstraint("kind IN ('forward','reverse_pickup')", name=op.f('ck_shipments_kind_valid')),
        sa.CheckConstraint("status IN ('shipped','in_transit','out_for_delivery','delivered','rto')", name=op.f('ck_shipments_status_valid')),
        sa.ForeignKeyConstraint(['order_id'], ['orders.id'], name=op.f('fk_shipments_order_id_orders'), ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_shipments')),
        sa.UniqueConstraint('carrier', 'awb', name='uq_shipments_carrier_awb'),
    )
    op.create_index('uq_shipments_one_forward_per_order', 'shipments', ['order_id'], unique=True, postgresql_where=sa.text("kind = 'forward'"))
    op.create_index('ix_shipments_order', 'shipments', ['order_id'])

    op.create_table(
        'shipment_events', _text('id'), _text('shipment_id'), _text('status'), _text('location'), _text('note'), _text('source'), _text('source_event_id', True),
        _ts('occurred_at', default=None), _ts('recorded_at', default='clock_timestamp()'),
        sa.ForeignKeyConstraint(['shipment_id'], ['shipments.id'], name=op.f('fk_shipment_events_shipment_id_shipments'), ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_shipment_events')),
        sa.UniqueConstraint('shipment_id', 'source_event_id', name='uq_shipment_events_source'),
    )
    op.create_index('ix_shipment_events_shipment', 'shipment_events', ['shipment_id', 'occurred_at'])

    op.create_table(
        'replacement_requests', _text('id'), _text('reference'), _text('order_id'), _text('order_line_id'), _text('customer_id'), sa.Column('quantity', sa.Integer(), nullable=False),
        _text('reason'), _text('description'), _text('status'), _text('customer_message'), _text('internal_note'), sa.Column('history', postgresql.JSONB(), nullable=False),
        _text('replacement_order_id', True), _text('reviewed_by', True), _ts('decided_at', True, None), _ts('created_at'),
        sa.CheckConstraint("status IN ('requested','information_needed','approved','stock_waiting','rejected','fulfilled')", name=op.f('ck_replacement_requests_status_valid')),
        sa.CheckConstraint('quantity >= 1', name=op.f('ck_replacement_requests_qty_positive')),
        sa.ForeignKeyConstraint(['order_id'], ['orders.id'], name=op.f('fk_replacement_requests_order_id_orders')),
        sa.ForeignKeyConstraint(['order_line_id'], ['order_lines.id'], name=op.f('fk_replacement_requests_order_line_id_order_lines')),
        sa.ForeignKeyConstraint(['customer_id'], ['customers.id'], name=op.f('fk_replacement_requests_customer_id_customers')),
        sa.ForeignKeyConstraint(['replacement_order_id'], ['orders.id'], name=op.f('fk_replacement_requests_replacement_order_id_orders')),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_replacement_requests')),
        sa.UniqueConstraint('reference', name=op.f('uq_replacement_requests_reference')),
    )
    op.create_index('uq_replacements_one_open_per_line', 'replacement_requests', ['order_line_id'], unique=True,
                    postgresql_where=sa.text("status IN ('requested','information_needed','approved','stock_waiting')"))
    op.create_index('ix_replacements_status_created', 'replacement_requests', ['status', 'created_at'])
    op.create_index('ix_replacements_order', 'replacement_requests', ['order_id'])

    op.create_table(
        'replacement_evidence', _text('id'), _text('customer_id'), _text('replacement_id', True), _text('content_type'), sa.Column('size_bytes', sa.Integer(), nullable=False),
        sa.Column('data', sa.LargeBinary(), nullable=False), _ts('created_at'),
        sa.ForeignKeyConstraint(['customer_id'], ['customers.id'], name=op.f('fk_replacement_evidence_customer_id_customers'), ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['replacement_id'], ['replacement_requests.id'], name=op.f('fk_replacement_evidence_replacement_id_replacement_requests'), ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_replacement_evidence')),
    )
    op.create_index('ix_replacement_evidence_request', 'replacement_evidence', ['replacement_id'])

    # orders placed before this migration get their opening timeline entry
    op.execute(
        "INSERT INTO order_events (id, order_id, from_status, to_status, actor_type, note, at) "
        "SELECT 'ore_' || substr(id, 5), id, NULL, 'placed', 'system', '', placed_at FROM orders"
    )
    op.execute(
        "INSERT INTO order_events (id, order_id, from_status, to_status, actor_type, note, at) "
        "SELECT 'ore_c' || substr(id, 5), id, 'placed', 'cancelled', 'system', coalesce(cancel_reason, ''), payment_deadline FROM orders WHERE status = 'cancelled'"
    )


def downgrade() -> None:
    for table in ('replacement_evidence', 'replacement_requests', 'shipment_events', 'shipments', 'invoices', 'invoice_counters', 'order_notes', 'order_events'):
        op.drop_table(table)
    op.execute("DELETE FROM orders WHERE kind = 'replacement'")
    op.execute("UPDATE stock_reservations SET state = 'released' WHERE state = 'dispatched'")
    op.drop_constraint(op.f('ck_stock_reservations_state_valid'), 'stock_reservations', type_='check')
    op.create_check_constraint(op.f('ck_stock_reservations_state_valid'), 'stock_reservations', "state IN ('held','committed','released')")
    op.drop_constraint(op.f('ck_orders_payment_status_valid'), 'orders', type_='check')
    op.create_check_constraint(op.f('ck_orders_payment_status_valid'), 'orders', "payment_status IN ('pending','paid','failed','expired')")
    op.drop_constraint(op.f('ck_orders_kind_valid'), 'orders', type_='check')
    op.drop_constraint(op.f('fk_orders_replaces_order_id_orders'), 'orders', type_='foreignkey')
    for col in ('cancelled_at', 'delivered_at', 'paid_at', 'replaces_order_id', 'kind'):
        op.drop_column('orders', col)
    op.execute('DROP SEQUENCE IF EXISTS replacement_reference_seq')
