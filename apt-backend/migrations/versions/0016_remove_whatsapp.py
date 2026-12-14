"""remove the WhatsApp channel and the email/WhatsApp notification preference

Deletes WhatsApp outbox rows and takes "whatsapp" out of saved broadcasts; a scheduled broadcast left with no channel is cancelled.
Consent history is kept as a record of what customers chose. The downgrade restores the columns, not the deleted values.

Revision ID: 0016
Revises: 0015
Create Date: 2026-12-14
"""
from alembic import op
import sqlalchemy as sa

revision = '0016'
down_revision = '0015'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("DELETE FROM notifications WHERE channel = 'whatsapp'")
    op.execute("UPDATE broadcasts SET channels = channels - 'whatsapp' WHERE channels ? 'whatsapp'")
    op.execute("UPDATE broadcasts SET status = 'cancelled', cancelled_at = now() WHERE status = 'scheduled' AND channels = '[]'::jsonb")
    op.drop_column('notification_preferences', 'marketing_whatsapp')
    op.drop_constraint(op.f('ck_customers_channel_valid'), 'customers', type_='check')
    op.drop_column('customers', 'notification_channel')


def downgrade() -> None:
    op.add_column('customers', sa.Column('notification_channel', sa.Text(), nullable=False, server_default='email'))
    op.create_check_constraint(op.f('ck_customers_channel_valid'), 'customers', "notification_channel IN ('email','whatsapp')")
    op.add_column('notification_preferences', sa.Column('marketing_whatsapp', sa.Boolean(), nullable=False, server_default=sa.false()))
