"""Add Phase 1 MVP fields (Stripe billing, phone/FCM, notifications, simulator metrics, per-user risk).

Revision ID: 002_phase1_mvp_fields
Revises: 001_initial_timescaledb
Create Date: 2026-11-26
"""
from alembic import op
import sqlalchemy as sa

revision = "002_phase1_mvp_fields"
down_revision = "001_initial_timescaledb"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("users", sa.Column("phone_number", sa.String(32), nullable=True))
    op.add_column("users", sa.Column("fcm_token", sa.String(255), nullable=True))
    op.add_column("users", sa.Column("subscription_status", sa.String(32), nullable=False, server_default="active"))
    op.add_column("users", sa.Column("stripe_customer_id", sa.String(128), nullable=True))
    op.add_column("users", sa.Column("stripe_subscription_id", sa.String(128), nullable=True))

    op.add_column("user_configs", sa.Column("notify_email", sa.Boolean(), nullable=False, server_default=sa.true()))
    op.add_column("user_configs", sa.Column("notify_sms", sa.Boolean(), nullable=False, server_default=sa.false()))
    op.add_column("user_configs", sa.Column("take_profit_pct", sa.Float(), nullable=False, server_default="0.5"))
    op.add_column("user_configs", sa.Column("stop_loss_multiple", sa.Float(), nullable=False, server_default="2.0"))
    op.add_column("user_configs", sa.Column("max_short_delta", sa.Float(), nullable=False, server_default="0.3"))

    op.add_column("trades", sa.Column("commission", sa.Float(), nullable=False, server_default="0.0"))
    op.add_column("trades", sa.Column("slippage_dollars", sa.Float(), nullable=False, server_default="0.0"))

    op.create_table(
        "notifications",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("user_id", sa.String(64), nullable=False, server_default="default"),
        sa.Column("alert_type", sa.String(48), nullable=False),
        sa.Column("severity", sa.String(16), nullable=False, server_default="info"),
        sa.Column("title", sa.String(160), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("channels_json", sa.Text(), nullable=False, server_default='["in_app"]'),
        sa.Column("is_read", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("created_at", sa.String(64), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("notifications")
    op.drop_column("trades", "slippage_dollars")
    op.drop_column("trades", "commission")
    op.drop_column("user_configs", "max_short_delta")
    op.drop_column("user_configs", "stop_loss_multiple")
    op.drop_column("user_configs", "take_profit_pct")
    op.drop_column("user_configs", "notify_sms")
    op.drop_column("user_configs", "notify_email")
    op.drop_column("users", "stripe_subscription_id")
    op.drop_column("users", "stripe_customer_id")
    op.drop_column("users", "subscription_status")
    op.drop_column("users", "fcm_token")
    op.drop_column("users", "phone_number")
