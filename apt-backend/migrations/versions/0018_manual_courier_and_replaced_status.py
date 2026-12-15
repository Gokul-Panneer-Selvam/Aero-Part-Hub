"""add manual courier booking fields to shipments and replaced status to orders

Revision ID: 0018
Revises: 0017
Create Date: 2026-12-15
"""
from alembic import op
import sqlalchemy as sa

revision = "0018"
down_revision = "0017"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_constraint(op.f("ck_orders_status_valid"), "orders", type_="check")
    op.create_check_constraint(
        op.f("ck_orders_status_valid"),
        "orders",
        "status IN ('placed','processing','packed','shipped','delivered','cancelled','replaced')",
    )
    op.add_column("shipments", sa.Column("carrier_name", sa.Text(), nullable=True))
    op.add_column("shipments", sa.Column("dispatch_date", sa.Date(), nullable=True))
    op.add_column("shipments", sa.Column("expected_delivery_date", sa.Date(), nullable=True))
    op.add_column("shipments", sa.Column("remarks", sa.Text(), nullable=False, server_default=""))
    op.add_column("shipments", sa.Column("last_notified_at", sa.DateTime(timezone=True), nullable=True))


def downgrade() -> None:
    op.drop_column("shipments", "last_notified_at")
    op.drop_column("shipments", "remarks")
    op.drop_column("shipments", "expected_delivery_date")
    op.drop_column("shipments", "dispatch_date")
    op.drop_column("shipments", "carrier_name")
    op.drop_constraint(op.f("ck_orders_status_valid"), "orders", type_="check")
    op.create_check_constraint(
        op.f("ck_orders_status_valid"),
        "orders",
        "status IN ('placed','processing','packed','shipped','delivered','cancelled')",
    )
