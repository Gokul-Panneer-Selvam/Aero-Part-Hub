"""m11 b2b: bulk price tiers

Revision ID: 0010
Revises: 0009
Create Date: 2026-12-10
"""
from alembic import op
import sqlalchemy as sa

revision = '0010'
down_revision = '0009'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        'price_tiers', sa.Column('id', sa.Text(), nullable=False), sa.Column('product_id', sa.Text(), nullable=False), sa.Column('min_quantity', sa.Integer(), nullable=False),
        sa.Column('discount_percent', sa.Numeric(5, 2), nullable=False), sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['product_id'], ['products.id'], name=op.f('fk_price_tiers_product_id_products'), ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_price_tiers')),
        sa.UniqueConstraint('product_id', 'min_quantity', name='uq_price_tiers_product_qty'),
        sa.CheckConstraint('min_quantity >= 2', name=op.f('ck_price_tiers_min_quantity_valid')),
        sa.CheckConstraint('discount_percent > 0 AND discount_percent <= 90', name=op.f('ck_price_tiers_discount_valid')),
    )


def downgrade() -> None:
    op.drop_table('price_tiers')
