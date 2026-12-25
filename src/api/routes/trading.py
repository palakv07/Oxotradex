"""Trading, risk gates, backtesting, and real-time portfolio endpoints."""

import json
from typing import Any, Dict
from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from src.alpaca_client import AlpacaClient
from src.api.dependencies import get_cache, get_current_user, get_db, get_event_bus
from src.config import Settings, get_settings
from src.db import Database
from src.quant_core import RUST_BACKEND_ACTIVE
from src.services.backtest import OptionsBacktester
from src.services.cache import CacheService
from src.services.messaging import EventBus
from src.services.user_settings import settings_for_user
from src.worker.tasks import execute_scan_cycle_sync, run_scan_cycle_task

router = APIRouter(prefix="/api/v1", tags=["trading"])


class KillSwitchRequest(BaseModel):
    active: bool


class ScanRequest(BaseModel):
    dry_run: bool = True
    async_worker: bool = False


class BacktestRequest(BaseModel):
    symbol: str = Field(default="SPY", min_length=1, max_length=10)
    lookback_days: int = Field(default=180, ge=60, le=730)
    initial_capital: float = Field(default=100000.0, ge=1000.0)
    contracts: int = Field(default=2, ge=1, le=20)


def _client_for_user(user_id: str, db: Database, settings: Settings) -> AlpacaClient:
    return AlpacaClient(settings=settings_for_user(settings, db, user_id))


@router.get("/portfolio")
def get_portfolio_summary(
    current_user: Dict[str, Any] = Depends(get_current_user),
    db: Database = Depends(get_db),
    cache: CacheService = Depends(get_cache),
    settings: Settings = Depends(get_settings),
) -> Dict[str, Any]:
    settings = settings_for_user(settings, db, current_user["id"])
    cache_key = f"portfolio:{current_user['id']}"
    cached = cache.get_json(cache_key)
    if cached:
        return cached

    client = _client_for_user(current_user["id"], db, settings)
    acct = client.get_account_info()
    open_trades = db.get_open_trades(user_id=current_user["id"])
    all_trades = db.get_all_trades(limit=500, user_id=current_user["id"])
    closed_trades = [t for t in all_trades if t["status"] == "CLOSED"]
    snapshots = db.get_user_snapshots(current_user["id"])
    target_equity = settings.TARGET_STARTING_EQUITY
    circuit_limit = target_equity * settings.DAILY_LOSS_CIRCUIT_BREAKER_PCT
    daily_pnl = float(acct["daily_pnl"])

    payload = {
        "account": acct,
        "open_positions_count": len(open_trades),
        "max_concurrent_positions": settings.MAX_CONCURRENT_POSITIONS,
        "kill_switch_active": db.is_kill_switch_active(current_user["id"]),
        "circuit_breaker_tripped": daily_pnl <= -circuit_limit or db.is_circuit_breaker_halted(current_user["id"]),
        "circuit_breaker_limit": circuit_limit,
        "closed_trades_count": len(closed_trades),
        "snapshots": snapshots,
        "stack": {
            "backend": "FastAPI",
            "database": "PostgreSQL + TimescaleDB" if "postgresql" in settings.DATABASE_URL else "SQLite (Local Fallback)",
            "cache": "Redis" if cache.is_redis_connected else "In-Memory Fallback",
            "quant_engine": "Rust (oxotradex_core)" if RUST_BACKEND_ACTIVE else "Python Fallback",
            "paper_mode": settings.PAPER,
            "dry_run": settings.DRY_RUN,
            "llm_provider": settings.LLM_PROVIDER,
        },
    }
    cache.set_json(cache_key, payload, ttl_seconds=10)
    return payload


@router.get("/positions")
def get_positions(
    current_user: Dict[str, Any] = Depends(get_current_user),
    db: Database = Depends(get_db),
) -> Dict[str, Any]:
    open_trades = db.get_open_trades(user_id=current_user["id"])
    all_trades = db.get_all_trades(limit=500, user_id=current_user["id"])
    closed_trades = [t for t in all_trades if t["status"] == "CLOSED"]
    return {"open": open_trades, "closed": closed_trades}


@router.get("/decisions")
def get_decisions(
    limit: int = 20,
    current_user: Dict[str, Any] = Depends(get_current_user),
    db: Database = Depends(get_db),
) -> Dict[str, Any]:
    rows = db.get_recent_decisions(limit=min(limit, 100), user_id=current_user["id"])
    for r in rows:
        try:
            r["gates"] = json.loads(r.get("risk_gate_results") or "[]")
        except Exception:
            r["gates"] = []
    return {"decisions": rows}


@router.get("/risk-gates")
def get_risk_gates(
    current_user: Dict[str, Any] = Depends(get_current_user),
    db: Database = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> Dict[str, Any]:
    settings = settings_for_user(settings, db, current_user["id"])
    return {
        "kill_switch_active": db.is_kill_switch_active(current_user["id"]),
        "circuit_breaker_halted": db.is_circuit_breaker_halted(current_user["id"]),
        "rules": [
            {"gate": "Gate 1: Kill-Switch", "rule": "Global emergency halt", "limit": "Inactive"},
            {"gate": "Gate 2: Daily Circuit Breaker", "rule": "Max daily loss", "limit": f"-{settings.DAILY_LOSS_CIRCUIT_BREAKER_PCT*100:.1f}%"},
            {"gate": "Gate 3: Max Concurrent Positions", "rule": "Open spread cap", "limit": str(settings.MAX_CONCURRENT_POSITIONS)},
            {"gate": "Gate 4: Defined-Risk Spreads", "rule": "No naked short options", "limit": ">= 2 hedged legs"},
            {"gate": "Gate 5: Short Delta Limit", "rule": "Short leg |delta|", "limit": f"<= {settings.MAX_SHORT_DELTA:.2f}"},
            {"gate": "Gate 6: Minimum Net Credit", "rule": "Credit per share", "limit": f">= ${settings.MIN_CREDIT:.2f}"},
            {"gate": "Gate 7: Liquidity Filter", "rule": "Bid-Ask & OI", "limit": f"Spread <= ${settings.MAX_BID_ASK_SPREAD:.2f}, OI >= {settings.MIN_OPEN_INTEREST}"},
            {"gate": "Gate 8: Position Sizing", "rule": "Max equity risk / trade", "limit": f"<= {settings.MAX_EQUITY_RISK_PER_TRADE_PCT*100:.1f}%"},
        ],
    }


@router.post("/kill-switch")
def toggle_kill_switch(
    body: KillSwitchRequest,
    current_user: Dict[str, Any] = Depends(get_current_user),
    db: Database = Depends(get_db),
    cache: CacheService = Depends(get_cache),
    bus: EventBus = Depends(get_event_bus),
) -> Dict[str, Any]:
    db.set_kill_switch(body.active, current_user["id"])
    cache.set_json(f"portfolio:{current_user['id']}", None, ttl_seconds=1)
    bus.publish_event("risk.kill_switch", {"active": body.active, "user_id": current_user["id"]})
    return {"kill_switch_active": db.is_kill_switch_active(current_user["id"])}


@router.post("/scan")
def trigger_scan(
    body: ScanRequest,
    current_user: Dict[str, Any] = Depends(get_current_user),
    cache: CacheService = Depends(get_cache),
) -> Dict[str, Any]:
    if body.async_worker and run_scan_cycle_task is not None:
        try:
            task = run_scan_cycle_task.delay(dry_run=body.dry_run, user_id=current_user["id"])
            return {"queued": True, "task_id": task.id}
        except Exception:
            pass
    result = execute_scan_cycle_sync(dry_run=body.dry_run, user_id=current_user["id"])
    cache.set_json(f"portfolio:{current_user['id']}", None, ttl_seconds=1)
    return {"queued": False, **result}


@router.post("/backtest")
def run_backtest(
    body: BacktestRequest,
    current_user: Dict[str, Any] = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
) -> Dict[str, Any]:
    backtester = OptionsBacktester(settings=settings)
    return backtester.run_backtest(
        symbol=body.symbol.upper(),
        lookback_days=body.lookback_days,
        initial_capital=body.initial_capital,
        contracts=body.contracts,
    )
