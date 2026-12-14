"""refresh token rotation: remember the previous refresh token to detect reuse

Revision ID: 0012
Revises: 0011
Create Date: 2026-12-13
"""
from alembic import op
import sqlalchemy as sa

revision = '0012'
down_revision = '0011'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column('sessions', sa.Column('previous_token_hash', sa.Text(), nullable=True))
    op.add_column('sessions', sa.Column('rotated_at', sa.DateTime(timezone=True), nullable=True))
    op.create_index(op.f('ix_sessions_previous_token_hash'), 'sessions', ['previous_token_hash'])


def downgrade() -> None:
    op.drop_index(op.f('ix_sessions_previous_token_hash'), table_name='sessions')
    op.drop_column('sessions', 'rotated_at')
    op.drop_column('sessions', 'previous_token_hash')
