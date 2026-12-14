"""m07 shipping: carrier booking, labels, exception status, product dimensions

Revision ID: 0006
Revises: 0005
Create Date: 2026-12-03
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = '0006'
down_revision = '0005'
branch_labels = None
depends_on = None


def upgrade() -> None:
    for column in ('length_cm', 'width_cm', 'height_cm'):
        op.add_column('products', sa.Column(column, sa.Integer(), nullable=True))
    op.add_column('shipments', sa.Column('label', sa.LargeBinary(), nullable=True))
    op.add_column('shipments', sa.Column('label_content_type', sa.Text(), nullable=True))
    op.add_column('shipments', sa.Column('last_polled_at', sa.DateTime(timezone=True), nullable=True))
    op.add_column('shipments', sa.Column('packages', postgresql.JSONB(), nullable=False, server_default=sa.text("'[]'::jsonb")))
    op.drop_constraint(op.f('ck_shipments_status_valid'), 'shipments', type_='check')
    op.create_check_constraint(op.f('ck_shipments_status_valid'), 'shipments', "status IN ('shipped','in_transit','out_for_delivery','delivered','exception','rto')")
    op.create_index('ix_shipments_open_poll', 'shipments', ['last_polled_at'], postgresql_where=sa.text("status NOT IN ('delivered','rto')"))


def downgrade() -> None:
    op.drop_index('ix_shipments_open_poll', table_name='shipments', postgresql_where=sa.text("status NOT IN ('delivered','rto')"))
    op.execute("UPDATE shipments SET status = 'in_transit' WHERE status = 'exception'")
    op.drop_constraint(op.f('ck_shipments_status_valid'), 'shipments', type_='check')
    op.create_check_constraint(op.f('ck_shipments_status_valid'), 'shipments', "status IN ('shipped','in_transit','out_for_delivery','delivered','rto')")
    for column in ('packages', 'last_polled_at', 'label_content_type', 'label'):
        op.drop_column('shipments', column)
    for column in ('height_cm', 'width_cm', 'length_cm'):
        op.drop_column('products', column)
