"""SQLAlchemy 2.0 ORM Models for PostgreSQL + TimescaleDB (with SQLite compatibility)."""

from datetime import datetime, timezone
from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    """Declarative base for all Oxotradex ORM models."""


class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    full_name: Mapped[str] = mapped_column(String(120), default="Trader")
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    phone_number: Mapped[str | None] = mapped_column(String(32), nullable=True)
    fcm_token: Mapped[str | None] = mapped_column(String(255), nullable=True)
    role: Mapped[str] = mapped_column(String(32), default="trader")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    subscription_tier: Mapped[str] = mapped_column(String(32), default="free")
    subscription_status: Mapped[str] = mapped_column(String(32), default="active")
    stripe_customer_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    stripe_subscription_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class UserConnectionConfig(Base):
    """Encrypted per-user broker & LLM credentials and custom risk parameters."""

    __tablename__ = "user_configs"

    user_id: Mapped[str] = mapped_column(String(64), ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    encrypted_alpaca_key: Mapped[str | None] = mapped_column(Text, nullable=True)
    encrypted_alpaca_secret: Mapped[str | None] = mapped_column(Text, nullable=True)
    llm_provider: Mapped[str] = mapped_column(String(32), default="mock")
    llm_model: Mapped[str] = mapped_column(String(64), default="gemini-2.5-flash")
    encrypted_llm_api_key: Mapped[str | None] = mapped_column(Text, nullable=True)
    dry_run: Mapped[bool] = mapped_column(Boolean, default=True)
    notify_email: Mapped[bool] = mapped_column(Boolean, default=True)
    notify_sms: Mapped[bool] = mapped_column(Boolean, default=False)
    max_risk_per_trade_pct: Mapped[float] = mapped_column(Float, default=0.03)
    max_concurrent_positions: Mapped[int] = mapped_column(Integer, default=5)
    daily_loss_limit_pct: Mapped[float] = mapped_column(Float, default=0.025)
    take_profit_pct: Mapped[float] = mapped_column(Float, default=0.50)
    stop_loss_multiple: Mapped[float] = mapped_column(Float, default=2.0)
    max_short_delta: Mapped[float] = mapped_column(Float, default=0.30)
    universe_json: Mapped[str] = mapped_column(Text, default='["SPY","QQQ","IWM","AAPL","MSFT","NVDA"]')
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now)


class Trade(Base):
    __tablename__ = "trades"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[str] = mapped_column(String(64), default="default", index=True)
    symbol: Mapped[str] = mapped_column(String(16), index=True, nullable=False)
    strategy_type: Mapped[str] = mapped_column(String(32), nullable=False)
    status: Mapped[str] = mapped_column(String(16), index=True, nullable=False)
    legs_json: Mapped[str] = mapped_column(Text, nullable=False)
    contracts: Mapped[int] = mapped_column(Integer, nullable=False)
    entry_credit: Mapped[float] = mapped_column(Float, nullable=False)
    total_credit: Mapped[float] = mapped_column(Float, nullable=False)
    max_loss: Mapped[float] = mapped_column(Float, nullable=False)
    total_max_loss: Mapped[float] = mapped_column(Float, nullable=False)
    commission: Mapped[float] = mapped_column(Float, default=0.0)
    slippage_dollars: Mapped[float] = mapped_column(Float, default=0.0)
    entry_time: Mapped[str] = mapped_column(String(64), nullable=False)
    exit_time: Mapped[str | None] = mapped_column(String(64), nullable=True)
    exit_cost: Mapped[float | None] = mapped_column(Float, nullable=True)
    realized_pnl: Mapped[float | None] = mapped_column(Float, nullable=True)
    exit_reason: Mapped[str | None] = mapped_column(String(64), nullable=True)
    alpaca_order_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    created_at: Mapped[str] = mapped_column(String(64), nullable=False)
    updated_at: Mapped[str] = mapped_column(String(64), nullable=False)


class Decision(Base):
    __tablename__ = "decisions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[str] = mapped_column(String(64), default="default", index=True)
    timestamp: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    regime_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    candidates_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    llm_raw_response: Mapped[str | None] = mapped_column(Text, nullable=True)
    selected_action: Mapped[str | None] = mapped_column(String(128), nullable=True)
    risk_gate_results: Mapped[str | None] = mapped_column(Text, nullable=True)
    risk_verdict: Mapped[str] = mapped_column(String(16), nullable=False)
    rejection_reason: Mapped[str | None] = mapped_column(Text, nullable=True)


class NotificationAlert(Base):
    """Persistent alert audit log for trade execution, TP/SL, circuit breaker, and kill switch."""

    __tablename__ = "notifications"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[str] = mapped_column(String(64), default="default", index=True)
    alert_type: Mapped[str] = mapped_column(String(48), nullable=False)
    severity: Mapped[str] = mapped_column(String(16), default="info")
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    channels_json: Mapped[str] = mapped_column(Text, default='["in_app"]')
    is_read: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[str] = mapped_column(String(64), nullable=False)


class DailySnapshot(Base):
    __tablename__ = "daily_snapshots"

    date: Mapped[str] = mapped_column(String(32), primary_key=True)
    starting_equity: Mapped[float] = mapped_column(Float, nullable=False)
    current_equity: Mapped[float] = mapped_column(Float, nullable=False)
    daily_pnl: Mapped[float] = mapped_column(Float, nullable=False)
    daily_pnl_pct: Mapped[float] = mapped_column(Float, nullable=False)
    open_positions_count: Mapped[int] = mapped_column(Integer, nullable=False)
    circuit_breaker_tripped: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    updated_at: Mapped[str] = mapped_column(String(64), nullable=False)


class EquityTimeseries(Base):
    """Time-series table converted to a TimescaleDB hypertable in PostgreSQL migrations."""

    __tablename__ = "equity_timeseries"

    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), primary_key=True, default=utc_now)
    user_id: Mapped[str] = mapped_column(String(64), primary_key=True, default="default")
    equity: Mapped[float] = mapped_column(Float, nullable=False)
    daily_pnl: Mapped[float] = mapped_column(Float, nullable=False)
    open_positions: Mapped[int] = mapped_column(Integer, nullable=False)


class SystemState(Base):
    __tablename__ = "system_state"

    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    value: Mapped[str] = mapped_column(Text, nullable=False)
    updated_at: Mapped[str] = mapped_column(String(64), nullable=False)
