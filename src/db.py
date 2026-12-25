"""Database persistence layer backed by SQLAlchemy (PostgreSQL + TimescaleDB in prod, SQLite fallback)."""

import json
import uuid
from datetime import datetime, date, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy import create_engine, select, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import sessionmaker, Session

from src.config import get_settings
from src.models import (
    Base,
    DailySnapshot,
    Decision,
    EquityTimeseries,
    NotificationAlert,
    SystemState,
    Trade,
    User,
    UserConnectionConfig,
)


def _to_sync_url(url: str) -> str:
    """Convert async driver URLs to sync SQLAlchemy driver URLs for sync worker/CLI paths."""
    if url.startswith("postgresql+asyncpg://"):
        return url.replace("postgresql+asyncpg://", "postgresql+psycopg2://", 1)
    if url.startswith("sqlite+aiosqlite://"):
        return url.replace("sqlite+aiosqlite://", "sqlite://", 1)
    return url


class Database:
    """Thread-safe SQLAlchemy repository supporting PostgreSQL/TimescaleDB and SQLite."""

    def __init__(self, db_path: Optional[str] = None, database_url: Optional[str] = None):
        settings = get_settings()
        if db_path:
            self.db_url = f"sqlite:///{db_path}" if "://" not in db_path else _to_sync_url(db_path)
        elif database_url:
            self.db_url = _to_sync_url(database_url)
        else:
            env_url = settings.DATABASE_URL
            if env_url.startswith("sqlite") and settings.DB_PATH != "alpaca_agent.db":
                self.db_url = f"sqlite:///{settings.DB_PATH}"
            else:
                self.db_url = _to_sync_url(env_url)

        connect_args = {"check_same_thread": False} if self.db_url.startswith("sqlite") else {}
        pool_kwargs = {} if self.db_url.startswith("sqlite") else {"pool_size": 10, "max_overflow": 20, "pool_pre_ping": True}
        try:
            self.engine: Engine = create_engine(self.db_url, connect_args=connect_args, **pool_kwargs)
            self.SessionLocal = sessionmaker(bind=self.engine, autoflush=False, autocommit=False, expire_on_commit=False)
            self._init_db()
        except Exception:
            if get_settings().REQUIRE_DATABASE:
                raise
            # Fall back to local SQLite when the configured backend (e.g. Postgres) is unavailable.
            self.db_url = f"sqlite:///./{settings.DB_PATH}"
            connect_args = {"check_same_thread": False}
            self.engine = create_engine(self.db_url, connect_args=connect_args)
            self.SessionLocal = sessionmaker(bind=self.engine, autoflush=False, autocommit=False, expire_on_commit=False)
            self._init_db()

    def _session(self) -> Session:
        return self.SessionLocal()

    def _init_db(self) -> None:
        """Create schema and ensure default system flags exist."""
        Base.metadata.create_all(bind=self.engine)
        if self.db_url.startswith("postgresql"):
            try:
                with self.engine.begin() as conn:
                    conn.execute(text("CREATE EXTENSION IF NOT EXISTS timescaledb CASCADE;"))
                    conn.execute(
                        text("SELECT create_hypertable('equity_timeseries', 'recorded_at', if_not_exists => TRUE);")
                    )
            except Exception:
                pass

        now = datetime.now(timezone.utc).isoformat()
        with self._session() as session:
            for key in ("kill_switch", "circuit_breaker_halt"):
                existing = session.get(SystemState, key)
                if existing is None:
                    session.add(SystemState(key=key, value="0", updated_at=now))
            session.commit()

    # --------------------------------------------------------------------------
    # System State & Kill-Switch Methods
    # --------------------------------------------------------------------------
    def get_state(self, key: str, default: str = "") -> str:
        with self._session() as session:
            row = session.get(SystemState, key)
            return row.value if row else default

    def set_state(self, key: str, value: str) -> None:
        now = datetime.now(timezone.utc).isoformat()
        with self._session() as session:
            row = session.get(SystemState, key)
            if row is None:
                session.add(SystemState(key=key, value=str(value), updated_at=now))
            else:
                row.value = str(value)
                row.updated_at = now
            session.commit()

    def is_kill_switch_active(self, user_id: str = "default") -> bool:
        # The operator's global switch halts everyone; each user also has their own.
        keys = {"kill_switch", self._key("kill_switch", user_id)}
        return any(self.get_state(k, "0") == "1" for k in keys)

    @staticmethod
    def _key(name: str, user_id: str) -> str:
        return name if user_id == "default" else f"{name}:{user_id}"

    def set_kill_switch(self, active: bool, user_id: str = "default") -> None:
        self.set_state(self._key("kill_switch", user_id), "1" if active else "0")

    def is_circuit_breaker_halted(self, user_id: str = "default") -> bool:
        return self.get_state(self._key("circuit_breaker_halt", user_id), "0") == "1"

    def set_circuit_breaker_halt(self, halted: bool, user_id: str = "default") -> None:
        self.set_state(self._key("circuit_breaker_halt", user_id), "1" if halted else "0")

    # --------------------------------------------------------------------------
    # Trades Persistence Methods
    # --------------------------------------------------------------------------
    def record_trade_entry(self, trade_data: Dict[str, Any], user_id: str = "default") -> None:
        now = datetime.now(timezone.utc).isoformat()
        with self._session() as session:
            trade = Trade(
                id=trade_data["id"],
                user_id=trade_data.get("user_id", user_id),
                symbol=trade_data["symbol"],
                strategy_type=trade_data["strategy_type"],
                status=trade_data.get("status", "OPEN"),
                legs_json=json.dumps(trade_data["legs"]),
                contracts=int(trade_data["contracts"]),
                entry_credit=float(trade_data["entry_credit"]),
                total_credit=float(trade_data["total_credit"]),
                max_loss=float(trade_data["max_loss"]),
                total_max_loss=float(trade_data["total_max_loss"]),
                commission=float(trade_data.get("commission", 0.0)),
                slippage_dollars=float(trade_data.get("slippage_dollars", 0.0)),
                entry_time=trade_data.get("entry_time", now),
                alpaca_order_id=trade_data.get("alpaca_order_id"),
                created_at=now,
                updated_at=now,
            )
            session.add(trade)
            session.commit()

    def update_trade_exit(self, trade_id: str, exit_cost: float, realized_pnl: float, exit_reason: str) -> None:
        now = datetime.now(timezone.utc).isoformat()
        with self._session() as session:
            trade = session.get(Trade, trade_id)
            if trade:
                trade.status = "CLOSED"
                trade.exit_time = now
                trade.exit_cost = float(exit_cost)
                trade.realized_pnl = float(realized_pnl)
                trade.exit_reason = exit_reason
                trade.updated_at = now
                session.commit()

    def _trade_to_dict(self, trade: Trade) -> Dict[str, Any]:
        return {
            "id": trade.id,
            "user_id": trade.user_id,
            "symbol": trade.symbol,
            "strategy_type": trade.strategy_type,
            "status": trade.status,
            "legs_json": trade.legs_json,
            "legs": json.loads(trade.legs_json),
            "contracts": trade.contracts,
            "entry_credit": trade.entry_credit,
            "total_credit": trade.total_credit,
            "max_loss": trade.max_loss,
            "total_max_loss": trade.total_max_loss,
            "commission": trade.commission,
            "slippage_dollars": trade.slippage_dollars,
            "entry_time": trade.entry_time,
            "exit_time": trade.exit_time,
            "exit_cost": trade.exit_cost,
            "realized_pnl": trade.realized_pnl,
            "exit_reason": trade.exit_reason,
            "alpaca_order_id": trade.alpaca_order_id,
            "created_at": trade.created_at,
            "updated_at": trade.updated_at,
        }

    def get_open_trades(self, user_id: Optional[str] = None) -> List[Dict[str, Any]]:
        with self._session() as session:
            stmt = select(Trade).where(Trade.status == "OPEN")
            if user_id:
                stmt = stmt.where(Trade.user_id == user_id)
            rows = session.scalars(stmt).all()
            return [self._trade_to_dict(r) for r in rows]

    def get_all_trades(self, limit: int = 100, user_id: Optional[str] = None) -> List[Dict[str, Any]]:
        with self._session() as session:
            stmt = select(Trade).order_by(Trade.created_at.desc()).limit(limit)
            if user_id:
                stmt = stmt.where(Trade.user_id == user_id)
            rows = session.scalars(stmt).all()
            return [self._trade_to_dict(r) for r in rows]

    # --------------------------------------------------------------------------
    # Decision Audit Logging
    # --------------------------------------------------------------------------
    def record_decision(
        self,
        regime_summary: str,
        candidates: List[Dict[str, Any]],
        llm_response: str,
        selected_action: str,
        risk_results: List[Dict[str, Any]],
        risk_verdict: str,
        rejection_reason: Optional[str] = None,
        user_id: str = "default",
    ) -> None:
        now = datetime.now(timezone.utc).isoformat()
        with self._session() as session:
            session.add(
                Decision(
                    user_id=user_id,
                    timestamp=now,
                    regime_summary=regime_summary,
                    candidates_json=json.dumps(candidates),
                    llm_raw_response=llm_response,
                    selected_action=selected_action,
                    risk_gate_results=json.dumps(risk_results),
                    risk_verdict=risk_verdict,
                    rejection_reason=rejection_reason,
                )
            )
            session.commit()

    def get_recent_decisions(self, limit: int = 20, user_id: Optional[str] = None) -> List[Dict[str, Any]]:
        with self._session() as session:
            stmt = select(Decision).order_by(Decision.timestamp.desc()).limit(limit)
            if user_id:
                stmt = stmt.where(Decision.user_id == user_id)
            rows = session.scalars(stmt).all()
            return [
                {
                    "id": r.id,
                    "user_id": r.user_id,
                    "timestamp": r.timestamp,
                    "regime_summary": r.regime_summary,
                    "candidates_json": r.candidates_json,
                    "llm_raw_response": r.llm_raw_response,
                    "selected_action": r.selected_action,
                    "risk_gate_results": r.risk_gate_results,
                    "risk_verdict": r.risk_verdict,
                    "rejection_reason": r.rejection_reason,
                }
                for r in rows
            ]

    # --------------------------------------------------------------------------
    # Notification Alerts Persistence
    # --------------------------------------------------------------------------
    def record_notification(
        self,
        user_id: str,
        alert_type: str,
        title: str,
        message: str,
        severity: str = "info",
        channels: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        alert_id = f"alrt_{uuid.uuid4().hex[:12]}"
        now = datetime.now(timezone.utc).isoformat()
        ch = channels or ["in_app"]
        with self._session() as session:
            row = NotificationAlert(
                id=alert_id,
                user_id=user_id,
                alert_type=alert_type,
                severity=severity,
                title=title,
                message=message,
                channels_json=json.dumps(ch),
                is_read=False,
                created_at=now,
            )
            session.add(row)
            session.commit()
        return {
            "id": alert_id,
            "user_id": user_id,
            "alert_type": alert_type,
            "severity": severity,
            "title": title,
            "message": message,
            "channels": ch,
            "is_read": False,
            "created_at": now,
        }

    def get_notifications(self, user_id: Optional[str] = None, limit: int = 30) -> List[Dict[str, Any]]:
        with self._session() as session:
            stmt = select(NotificationAlert).order_by(NotificationAlert.created_at.desc()).limit(limit)
            if user_id:
                stmt = stmt.where(NotificationAlert.user_id.in_([user_id, "default"]))
            rows = session.scalars(stmt).all()
            return [
                {
                    "id": r.id,
                    "user_id": r.user_id,
                    "alert_type": r.alert_type,
                    "severity": r.severity,
                    "title": r.title,
                    "message": r.message,
                    "channels": json.loads(r.channels_json),
                    "is_read": r.is_read,
                    "created_at": r.created_at,
                }
                for r in rows
            ]

    def mark_notification_read(self, alert_id: str) -> bool:
        with self._session() as session:
            row = session.get(NotificationAlert, alert_id)
            if not row:
                return False
            row.is_read = True
            session.commit()
            return True

    # --------------------------------------------------------------------------
    # Daily Snapshot & Equity Timeseries Tracking
    # --------------------------------------------------------------------------
    def record_daily_snapshot(
        self,
        current_equity: float,
        starting_equity: float,
        open_positions: int,
        circuit_breaker: bool,
        user_id: str = "default",
    ) -> None:
        today_str = date.today().isoformat()
        daily_pnl = current_equity - starting_equity
        daily_pnl_pct = daily_pnl / starting_equity if starting_equity > 0 else 0.0
        now_dt = datetime.now(timezone.utc)
        now = now_dt.isoformat()

        with self._session() as session:
            snap = session.get(DailySnapshot, today_str)
            if snap is None:
                session.add(
                    DailySnapshot(
                        date=today_str,
                        starting_equity=starting_equity,
                        current_equity=current_equity,
                        daily_pnl=daily_pnl,
                        daily_pnl_pct=daily_pnl_pct,
                        open_positions_count=open_positions,
                        circuit_breaker_tripped=1 if circuit_breaker else 0,
                        updated_at=now,
                    )
                )
            else:
                snap.current_equity = current_equity
                snap.daily_pnl = daily_pnl
                snap.daily_pnl_pct = daily_pnl_pct
                snap.open_positions_count = open_positions
                snap.circuit_breaker_tripped = 1 if circuit_breaker else 0
                snap.updated_at = now

            session.add(
                EquityTimeseries(
                    recorded_at=now_dt,
                    user_id=user_id,
                    equity=current_equity,
                    daily_pnl=daily_pnl,
                    open_positions=open_positions,
                )
            )
            session.commit()

    def get_latest_daily_snapshot(self) -> Optional[Dict[str, Any]]:
        today_str = date.today().isoformat()
        with self._session() as session:
            r = session.get(DailySnapshot, today_str)
            if not r:
                return None
            return {
                "date": r.date,
                "starting_equity": r.starting_equity,
                "current_equity": r.current_equity,
                "daily_pnl": r.daily_pnl,
                "daily_pnl_pct": r.daily_pnl_pct,
                "open_positions_count": r.open_positions_count,
                "circuit_breaker_tripped": r.circuit_breaker_tripped,
                "updated_at": r.updated_at,
            }

    def get_all_snapshots(self) -> List[Dict[str, Any]]:
        with self._session() as session:
            rows = session.scalars(select(DailySnapshot).order_by(DailySnapshot.date.asc())).all()
            return [
                {
                    "date": r.date,
                    "starting_equity": r.starting_equity,
                    "current_equity": r.current_equity,
                    "daily_pnl": r.daily_pnl,
                    "daily_pnl_pct": r.daily_pnl_pct,
                    "open_positions_count": r.open_positions_count,
                    "circuit_breaker_tripped": r.circuit_breaker_tripped,
                    "updated_at": r.updated_at,
                }
                for r in rows
            ]

    # --------------------------------------------------------------------------
    def get_user_snapshots(self, user_id: str) -> List[Dict[str, Any]]:
        """Last equity reading per day for one user."""
        with self._session() as session:
            rows = session.scalars(select(EquityTimeseries).where(EquityTimeseries.user_id == user_id)
                                   .order_by(EquityTimeseries.recorded_at)).all()
            days = {r.recorded_at.date().isoformat(): r for r in rows}
            return [{"date": d, "current_equity": r.equity, "daily_pnl": r.daily_pnl} for d, r in days.items()]

    def list_trading_user_ids(self) -> List[str]:
        with self._session() as session:
            return list(session.scalars(select(UserConnectionConfig.user_id).join(User, User.id == UserConnectionConfig.user_id)
                        .where(User.is_active, UserConnectionConfig.encrypted_alpaca_key.is_not(None))))

    # Multi-User, Billing & Connection Configuration Methods
    # --------------------------------------------------------------------------
    def create_user(
        self,
        email: str,
        hashed_password: str,
        full_name: str = "Trader",
        phone_number: Optional[str] = None,
    ) -> Dict[str, Any]:
        user_id = f"usr_{uuid.uuid4().hex[:12]}"
        with self._session() as session:
            user = User(
                id=user_id,
                email=email.lower().strip(),
                full_name=full_name,
                hashed_password=hashed_password,
                phone_number=phone_number,
            )
            session.add(user)
            session.add(UserConnectionConfig(user_id=user_id))
            session.commit()
            return {
                "id": user.id,
                "email": user.email,
                "full_name": user.full_name,
                "phone_number": user.phone_number,
                "role": user.role,
                "subscription_tier": user.subscription_tier,
                "subscription_status": user.subscription_status,
            }

    def _user_to_dict(self, user: User, include_password: bool = False) -> Dict[str, Any]:
        data: Dict[str, Any] = {
            "id": user.id,
            "email": user.email,
            "full_name": user.full_name,
            "phone_number": user.phone_number,
            "fcm_token": user.fcm_token,
            "role": user.role,
            "is_active": user.is_active,
            "subscription_tier": user.subscription_tier,
            "subscription_status": user.subscription_status,
            "stripe_customer_id": user.stripe_customer_id,
            "stripe_subscription_id": user.stripe_subscription_id,
        }
        if include_password:
            data["hashed_password"] = user.hashed_password
        return data

    def get_user_by_email(self, email: str) -> Optional[Dict[str, Any]]:
        with self._session() as session:
            user = session.scalar(select(User).where(User.email == email.lower().strip()))
            return self._user_to_dict(user, include_password=True) if user else None

    def get_user_by_id(self, user_id: str) -> Optional[Dict[str, Any]]:
        with self._session() as session:
            user = session.get(User, user_id)
            return self._user_to_dict(user, include_password=False) if user else None

    def update_user_profile(self, user_id: str, updates: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        with self._session() as session:
            user = session.get(User, user_id)
            if not user:
                return None
            for field in (
                "full_name",
                "phone_number",
                "fcm_token",
                "subscription_tier",
                "subscription_status",
                "stripe_customer_id",
                "stripe_subscription_id",
            ):
                if field in updates and updates[field] is not None:
                    setattr(user, field, updates[field])
            session.commit()
            return self._user_to_dict(user, include_password=False)

    def get_user_config(self, user_id: str) -> Dict[str, Any]:
        with self._session() as session:
            cfg = session.get(UserConnectionConfig, user_id)
            if cfg is None:
                cfg = UserConnectionConfig(user_id=user_id)
                session.add(cfg)
                session.commit()
            return {
                "user_id": cfg.user_id,
                "encrypted_alpaca_key": cfg.encrypted_alpaca_key,
                "encrypted_alpaca_secret": cfg.encrypted_alpaca_secret,
                "llm_provider": cfg.llm_provider,
                "llm_model": cfg.llm_model,
                "encrypted_llm_api_key": cfg.encrypted_llm_api_key,
                "dry_run": cfg.dry_run,
                "notify_email": cfg.notify_email,
                "notify_sms": cfg.notify_sms,
                "max_risk_per_trade_pct": cfg.max_risk_per_trade_pct,
                "max_concurrent_positions": cfg.max_concurrent_positions,
                "daily_loss_limit_pct": cfg.daily_loss_limit_pct,
                "take_profit_pct": cfg.take_profit_pct,
                "stop_loss_multiple": cfg.stop_loss_multiple,
                "max_short_delta": cfg.max_short_delta,
                "universe": json.loads(cfg.universe_json),
            }

    def update_user_config(self, user_id: str, updates: Dict[str, Any]) -> Dict[str, Any]:
        with self._session() as session:
            cfg = session.get(UserConnectionConfig, user_id)
            if cfg is None:
                cfg = UserConnectionConfig(user_id=user_id)
                session.add(cfg)

            for field in (
                "encrypted_alpaca_key",
                "encrypted_alpaca_secret",
                "llm_provider",
                "llm_model",
                "encrypted_llm_api_key",
                "dry_run",
                "notify_email",
                "notify_sms",
                "max_risk_per_trade_pct",
                "max_concurrent_positions",
                "daily_loss_limit_pct",
                "take_profit_pct",
                "stop_loss_multiple",
                "max_short_delta",
            ):
                if field in updates and updates[field] is not None:
                    setattr(cfg, field, updates[field])

            if "universe" in updates and updates["universe"] is not None:
                cfg.universe_json = json.dumps(updates["universe"])

            cfg.updated_at = datetime.now(timezone.utc)
            session.commit()
        return self.get_user_config(user_id)
