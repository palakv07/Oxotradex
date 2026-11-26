"""Initial schema with TimescaleDB hypertable for equity_timeseries.

Revision ID: 001_initial_timescaledb
Revises:
Create Date: 2026-11-26
"""
from alembic import op
import sqlalchemy as sa

revision = "001_initial_timescaledb"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("email", sa.String(255), nullable=False, unique=True),
        sa.Column("full_name", sa.String(120), nullable=False, server_default="Trader"),
        sa.Column("hashed_password", sa.String(255), nullable=False),
        sa.Column("role", sa.String(32), nullable=False, server_default="trader"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("subscription_tier", sa.String(32), nullable=False, server_default="free"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_table(
        "user_configs",
        sa.Column("user_id", sa.String(64), sa.ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("encrypted_alpaca_key", sa.Text(), nullable=True),
        sa.Column("encrypted_alpaca_secret", sa.Text(), nullable=True),
        sa.Column("llm_provider", sa.String(32), nullable=False, server_default="mock"),
        sa.Column("llm_model", sa.String(64), nullable=False, server_default="gemini-2.5-flash"),
        sa.Column("encrypted_llm_api_key", sa.Text(), nullable=True),
        sa.Column("dry_run", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("max_risk_per_trade_pct", sa.Float(), nullable=False, server_default="0.03"),
        sa.Column("max_concurrent_positions", sa.Integer(), nullable=False, server_default="5"),
        sa.Column("daily_loss_limit_pct", sa.Float(), nullable=False, server_default="0.025"),
        sa.Column("universe_json", sa.Text(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_table(
        "trades",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("user_id", sa.String(64), nullable=False, server_default="default"),
        sa.Column("symbol", sa.String(16), nullable=False),
        sa.Column("strategy_type", sa.String(32), nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("legs_json", sa.Text(), nullable=False),
        sa.Column("contracts", sa.Integer(), nullable=False),
        sa.Column("entry_credit", sa.Float(), nullable=False),
        sa.Column("total_credit", sa.Float(), nullable=False),
        sa.Column("max_loss", sa.Float(), nullable=False),
        sa.Column("total_max_loss", sa.Float(), nullable=False),
        sa.Column("entry_time", sa.String(64), nullable=False),
        sa.Column("exit_time", sa.String(64), nullable=True),
        sa.Column("exit_cost", sa.Float(), nullable=True),
        sa.Column("realized_pnl", sa.Float(), nullable=True),
        sa.Column("exit_reason", sa.String(64), nullable=True),
        sa.Column("alpaca_order_id", sa.String(128), nullable=True),
        sa.Column("created_at", sa.String(64), nullable=False),
        sa.Column("updated_at", sa.String(64), nullable=False),
    )
    op.create_table(
        "decisions",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("user_id", sa.String(64), nullable=False, server_default="default"),
        sa.Column("timestamp", sa.String(64), nullable=False),
        sa.Column("regime_summary", sa.Text(), nullable=True),
        sa.Column("candidates_json", sa.Text(), nullable=True),
        sa.Column("llm_raw_response", sa.Text(), nullable=True),
        sa.Column("selected_action", sa.String(128), nullable=True),
        sa.Column("risk_gate_results", sa.Text(), nullable=True),
        sa.Column("risk_verdict", sa.String(16), nullable=False),
        sa.Column("rejection_reason", sa.Text(), nullable=True),
    )
    op.create_table(
        "daily_snapshots",
        sa.Column("date", sa.String(32), primary_key=True),
        sa.Column("starting_equity", sa.Float(), nullable=False),
        sa.Column("current_equity", sa.Float(), nullable=False),
        sa.Column("daily_pnl", sa.Float(), nullable=False),
        sa.Column("daily_pnl_pct", sa.Float(), nullable=False),
        sa.Column("open_positions_count", sa.Integer(), nullable=False),
        sa.Column("circuit_breaker_tripped", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("updated_at", sa.String(64), nullable=False),
    )
    op.create_table(
        "equity_timeseries",
        sa.Column("recorded_at", sa.DateTime(timezone=True), primary_key=True),
        sa.Column("user_id", sa.String(64), primary_key=True, server_default="default"),
        sa.Column("equity", sa.Float(), nullable=False),
        sa.Column("daily_pnl", sa.Float(), nullable=False),
        sa.Column("open_positions", sa.Integer(), nullable=False),
    )
    op.create_table(
        "system_state",
        sa.Column("key", sa.String(64), primary_key=True),
        sa.Column("value", sa.Text(), nullable=False),
        sa.Column("updated_at", sa.String(64), nullable=False),
    )

    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        op.execute("CREATE EXTENSION IF NOT EXISTS timescaledb CASCADE;")
        op.execute("SELECT create_hypertable('equity_timeseries', 'recorded_at', if_not_exists => TRUE);")


def downgrade() -> None:
    op.drop_table("system_state")
    op.drop_table("equity_timeseries")
    op.drop_table("daily_snapshots")
    op.drop_table("decisions")
    op.drop_table("trades")
    op.drop_table("user_configs")
    op.drop_table("users")
