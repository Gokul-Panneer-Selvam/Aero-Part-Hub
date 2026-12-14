"""m08 support assistant: conversations, tickets, knowledge snapshot and sync jobs

Revision ID: 0007
Revises: 0006
Create Date: 2026-12-03
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = '0007'
down_revision = '0006'
branch_labels = None
depends_on = None


def _ts(name, default='now()', nullable=False):
    return sa.Column(name, sa.DateTime(timezone=True), server_default=sa.text(default) if default else None, nullable=nullable)


def _text(name, nullable=False):
    return sa.Column(name, sa.Text(), nullable=nullable)


def _int(name):
    return sa.Column(name, sa.Integer(), nullable=False)


def upgrade() -> None:
    op.execute('CREATE SEQUENCE IF NOT EXISTS ticket_reference_seq START 1001')
    op.create_table(
        'chat_conversations', _text('id'), _text('customer_id', True), _text('guest_token_hash', True), _text('status'), _text('ticket_id', True), sa.Column('context', postgresql.JSONB(), nullable=False),
        _int('message_count'), _ts('created_at'), _ts('last_activity_at'),
        sa.CheckConstraint("status IN ('open','handed_off')", name=op.f('ck_chat_conversations_status_valid')),
        sa.ForeignKeyConstraint(['customer_id'], ['customers.id'], name=op.f('fk_chat_conversations_customer_id_customers'), ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_chat_conversations')),
    )
    op.create_index('uq_chat_guest_token', 'chat_conversations', ['guest_token_hash'], unique=True, postgresql_where=sa.text('guest_token_hash IS NOT NULL'))
    op.create_index('ix_chat_customer', 'chat_conversations', ['customer_id', 'last_activity_at'])
    op.create_table(
        'chat_messages', _text('id'), _text('conversation_id'), _int('seq'), _text('role'), _text('kind'), _text('text'), sa.Column('product_ids', postgresql.JSONB(), nullable=False), _ts('created_at', 'clock_timestamp()'),
        sa.CheckConstraint("role IN ('user','assistant')", name=op.f('ck_chat_messages_role_valid')),
        sa.ForeignKeyConstraint(['conversation_id'], ['chat_conversations.id'], name=op.f('fk_chat_messages_conversation_id_chat_conversations'), ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_chat_messages')),
        sa.UniqueConstraint('conversation_id', 'seq', name='uq_chat_messages_conversation_seq'),
    )
    op.create_table(
        'support_tickets', _text('id'), _text('reference'), _text('customer_id'), _text('conversation_id', True), _text('order_id', True), _text('source'), _text('category'), _text('subject'), _text('message'),
        _text('status'), _text('assigned_to', True), _text('assigned_name', True), _text('resolution_note', True), _text('resolved_by', True), _text('resolved_by_name', True),
        _ts('resolved_at', None, True), _ts('created_at'), _int('version'),
        sa.CheckConstraint("status IN ('new','resolved')", name=op.f('ck_support_tickets_status_valid')),
        sa.CheckConstraint("source IN ('assistant','order')", name=op.f('ck_support_tickets_source_valid')),
        sa.CheckConstraint("category IN ('order_help','product_question','payment','shipping','replacement','account','other')", name=op.f('ck_support_tickets_category_valid')),
        sa.ForeignKeyConstraint(['customer_id'], ['customers.id'], name=op.f('fk_support_tickets_customer_id_customers')),
        sa.ForeignKeyConstraint(['conversation_id'], ['chat_conversations.id'], name=op.f('fk_support_tickets_conversation_id_chat_conversations'), ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['order_id'], ['orders.id'], name=op.f('fk_support_tickets_order_id_orders'), ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_support_tickets')),
        sa.UniqueConstraint('reference', name=op.f('uq_support_tickets_reference')),
    )
    op.create_index('ix_tickets_status_created', 'support_tickets', ['status', 'created_at'])
    op.create_index('ix_tickets_customer', 'support_tickets', ['customer_id', 'created_at'])
    op.create_index('ix_tickets_assigned', 'support_tickets', ['assigned_to', 'status'])
    op.create_table(
        'ticket_notes', _text('id'), _text('ticket_id'), _text('staff_id'), _text('staff_name'), _text('kind'), _text('body'), _ts('created_at', 'clock_timestamp()'),
        sa.ForeignKeyConstraint(['ticket_id'], ['support_tickets.id'], name=op.f('fk_ticket_notes_ticket_id_support_tickets'), ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_ticket_notes')),
    )
    op.create_index('ix_ticket_notes_ticket', 'ticket_notes', ['ticket_id', 'created_at'])
    op.create_table(
        'knowledge_items', _text('product_id'), _text('sku'), sa.Column('fields', postgresql.JSONB(), nullable=False), _text('content_hash'), _text('sync_job_id', True), _ts('indexed_at'),
        sa.ForeignKeyConstraint(['product_id'], ['products.id'], name=op.f('fk_knowledge_items_product_id_products'), ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('product_id', name=op.f('pk_knowledge_items')),
    )
    op.create_table(
        'knowledge_sync_jobs', _text('id'), _text('status'), _text('catalogue_version'), _text('requested_by', True), _text('retry_of', True), _int('new_count'), _int('updated_count'), _int('removed_count'),
        _int('indexed_count'), _int('failed_count'), _text('error', True), _ts('created_at'), _ts('started_at', None, True), _ts('finished_at', None, True),
        sa.CheckConstraint("status IN ('queued','running','completed','failed')", name=op.f('ck_knowledge_sync_jobs_status_valid')),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_knowledge_sync_jobs')),
    )
    op.create_index('uq_knowledge_one_active_job', 'knowledge_sync_jobs', [sa.text('(1)')], unique=True, postgresql_where=sa.text("status IN ('queued','running')"))
    op.create_index('ix_knowledge_jobs_created', 'knowledge_sync_jobs', ['created_at'])
    op.create_table(
        'knowledge_sync_items', _text('id'), _text('job_id'), _text('product_id'), _text('sku'), _text('name'), _text('change_type'), sa.Column('changed_fields', postgresql.JSONB(), nullable=False), sa.Column('payload', postgresql.JSONB(), nullable=True), _text('result'), _text('error', True),
        sa.CheckConstraint("change_type IN ('new','updated','removed')", name=op.f('ck_knowledge_sync_items_change_valid')),
        sa.CheckConstraint("result IN ('pending','indexed','failed')", name=op.f('ck_knowledge_sync_items_result_valid')),
        sa.ForeignKeyConstraint(['job_id'], ['knowledge_sync_jobs.id'], name=op.f('fk_knowledge_sync_items_job_id_knowledge_sync_jobs'), ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_knowledge_sync_items')),
        sa.UniqueConstraint('job_id', 'product_id', name='uq_knowledge_items_job_product'),
    )
    op.create_index('ix_knowledge_sync_items_job', 'knowledge_sync_items', ['job_id', 'result'])


def downgrade() -> None:
    for table in ('knowledge_sync_items', 'knowledge_sync_jobs', 'knowledge_items', 'ticket_notes', 'support_tickets', 'chat_messages', 'chat_conversations'):
        op.drop_table(table)
    op.execute('DROP SEQUENCE IF EXISTS ticket_reference_seq')
