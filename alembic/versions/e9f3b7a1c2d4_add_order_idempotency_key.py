"""add order idempotency key

Revision ID: e9f3b7a1c2d4
Revises: d6e1a8b2c4f7
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "e9f3b7a1c2d4"
down_revision: Union[str, None] = "d6e1a8b2c4f7"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("orders", sa.Column("idempotency_key", sa.String(length=128), nullable=True))
    op.create_index("ix_orders_idempotency_key", "orders", ["idempotency_key"], unique=True)

    # Evolution-only campaign infrastructure: remove it without deleting customer,
    # order, segment, or Push Subscription data.
    op.execute("DELETE FROM campaign_recipients WHERE channel = 'whatsapp'")
    op.execute("UPDATE campaigns SET channel = 'push' WHERE channel IN ('whatsapp', 'both')")

    op.drop_constraint("ck_campaign_recipients_channel", "campaign_recipients", type_="check")
    op.create_check_constraint(
        "ck_campaign_recipients_channel",
        "campaign_recipients",
        "channel IN ('push')",
    )
    op.drop_constraint("ck_campaigns_channel", "campaigns", type_="check")
    op.create_check_constraint(
        "ck_campaigns_channel",
        "campaigns",
        "channel IN ('push')",
    )

    for index_name in (
        "ix_campaign_recipients_next_attempt_at",
        "ix_campaign_recipients_queue",
    ):
        try:
            op.drop_index(index_name, table_name="campaign_recipients")
        except Exception:
            pass

    for column_name in (
        "next_attempt_at",
        "provider",
        "provider_message_id",
        "provider_status",
        "attempts",
    ):
        try:
            op.drop_column("campaign_recipients", column_name)
        except Exception:
            pass

    for table_name in ("whatsapp_attempts", "whatsapp_config"):
        try:
            op.drop_table(table_name)
        except Exception:
            pass


def downgrade() -> None:
    op.drop_index("ix_orders_idempotency_key", table_name="orders")
    op.drop_column("orders", "idempotency_key")
