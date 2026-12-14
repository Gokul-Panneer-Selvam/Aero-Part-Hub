"""multi-product bulk quotes (quote_items) and photo/video attachments on reviews (review_media)

Revision ID: 0015
Revises: 0014
Create Date: 2026-12-14
"""
from alembic import op
import sqlalchemy as sa

revision = '0015'
down_revision = '0014'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        'quote_items',
        sa.Column('id', sa.Text(), nullable=False),
        sa.Column('quote_id', sa.Text(), nullable=False),
        sa.Column('product_id', sa.Text(), nullable=True),
        sa.Column('product_name', sa.Text(), nullable=False),
        sa.Column('custom_build', sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column('quantity', sa.Integer(), nullable=False),
        sa.Column('sort_order', sa.Integer(), nullable=False, server_default='0'),
        sa.CheckConstraint('quantity >= 1', name=op.f('ck_quote_items_qty_positive')),
        sa.ForeignKeyConstraint(['quote_id'], ['quote_requests.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['product_id'], ['products.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_quote_items_quote', 'quote_items', ['quote_id', 'sort_order'])
    # every existing quote becomes a one-item quote
    op.execute(
        "INSERT INTO quote_items (id, quote_id, product_id, product_name, custom_build, quantity, sort_order) "
        "SELECT 'bqi_' || substr(id, 5), id, product_id, coalesce(product_name, 'Custom build'), custom_build, quantity, 0 FROM quote_requests"
    )

    op.create_table(
        'review_media',
        sa.Column('id', sa.Text(), nullable=False),
        sa.Column('customer_id', sa.Text(), nullable=False),
        sa.Column('review_id', sa.Text(), nullable=True),
        sa.Column('kind', sa.Text(), nullable=False),
        sa.Column('content_type', sa.Text(), nullable=False),
        sa.Column('size_bytes', sa.Integer(), nullable=False),
        sa.Column('storage_key', sa.Text(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.CheckConstraint("kind IN ('image','video')", name=op.f('ck_review_media_kind_valid')),
        sa.ForeignKeyConstraint(['customer_id'], ['customers.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['review_id'], ['reviews.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_review_media_review', 'review_media', ['review_id'])
    op.create_index('ix_review_media_customer_unattached', 'review_media', ['customer_id', 'review_id'])


def downgrade() -> None:
    op.drop_table('review_media')
    op.drop_table('quote_items')
