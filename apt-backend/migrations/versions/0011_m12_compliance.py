"""m12 compliance and legal: policy versions, privacy requests

Revision ID: 0011
Revises: 0010
Create Date: 2026-12-10
"""
from alembic import op
import sqlalchemy as sa

revision = '0011'
down_revision = '0010'
branch_labels = None
depends_on = None


def _ts(name, nullable=False, default='now()'):
    return sa.Column(name, sa.DateTime(timezone=True), server_default=sa.text(default) if default else None, nullable=nullable)


def upgrade() -> None:
    op.create_table(
        'policy_versions', sa.Column('id', sa.Text(), nullable=False), sa.Column('slug', sa.Text(), nullable=False), sa.Column('version', sa.Integer(), nullable=False),
        sa.Column('title', sa.Text(), nullable=False), sa.Column('body', sa.Text(), nullable=False), sa.Column('status', sa.Text(), nullable=False),
        sa.Column('change_note', sa.Text(), nullable=False, server_default=''), sa.Column('effective_on', sa.Date(), nullable=True),
        sa.Column('legal_reviewed_by', sa.Text(), nullable=True), sa.Column('legal_reviewed_on', sa.Date(), nullable=True),
        sa.Column('created_by', sa.Text(), nullable=True), sa.Column('published_by', sa.Text(), nullable=True), _ts('published_at', True, None), _ts('created_at'), _ts('updated_at'),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_policy_versions')),
        sa.CheckConstraint("status IN ('draft','published','archived')", name=op.f('ck_policy_versions_status_valid')),
    )
    op.create_index('uq_policy_slug_version', 'policy_versions', ['slug', 'version'], unique=True)
    op.create_index('uq_policy_one_draft', 'policy_versions', ['slug'], unique=True, postgresql_where=sa.text("status = 'draft'"))
    op.create_index('uq_policy_one_published', 'policy_versions', ['slug'], unique=True, postgresql_where=sa.text("status = 'published'"))
    op.create_table(
        'privacy_requests', sa.Column('id', sa.Text(), nullable=False), sa.Column('customer_id', sa.Text(), nullable=True), sa.Column('customer_email', sa.Text(), nullable=False),
        sa.Column('kind', sa.Text(), nullable=False, server_default='erasure'), sa.Column('status', sa.Text(), nullable=False, server_default='requested'),
        sa.Column('reason', sa.Text(), nullable=False, server_default=''), _ts('requested_at'), sa.Column('due_on', sa.Date(), nullable=False),
        sa.Column('handled_by', sa.Text(), nullable=True), _ts('handled_at', True, None), sa.Column('outcome_note', sa.Text(), nullable=False, server_default=''),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_privacy_requests')),
        sa.CheckConstraint("status IN ('requested','completed','rejected')", name=op.f('ck_privacy_requests_status_valid')),
        sa.CheckConstraint("kind IN ('erasure')", name=op.f('ck_privacy_requests_kind_valid')),
    )
    op.create_index('uq_privacy_one_open', 'privacy_requests', ['customer_id'], unique=True, postgresql_where=sa.text("status = 'requested'"))


def downgrade() -> None:
    op.drop_table('privacy_requests')
    op.drop_table('policy_versions')
