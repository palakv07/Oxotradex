"""Structured JSON & console logging utilities for Oxotradex."""

import json
import logging
import os
import sys
from datetime import datetime, timezone
from typing import Any, Dict, Optional

try:
    from rich.console import Console
    from rich.table import Table
    from rich.panel import Panel
    from rich.text import Text
    _HAS_RICH = True
except ImportError:
    _HAS_RICH = False

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass


class JsonLogFormatter(logging.Formatter):
    """Formats log records as structured single-line JSON for Grafana Loki / ELK / cloud collectors."""

    def format(self, record: logging.LogRecord) -> str:
        payload: Dict[str, Any] = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        extra_fields = getattr(record, "extra_fields", None)
        if isinstance(extra_fields, dict):
            payload.update(extra_fields)
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(payload, default=str)


def _build_logger() -> logging.Logger:
    log_format = os.getenv("LOG_FORMAT", "json").lower()
    handler = logging.StreamHandler(sys.stdout)
    if log_format == "json":
        handler.setFormatter(JsonLogFormatter())
    else:
        handler.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s"))

    lg = logging.getLogger("Oxotradex")
    lg.setLevel(logging.INFO)
    lg.handlers.clear()
    lg.addHandler(handler)
    lg.propagate = False
    return lg


logger = _build_logger()
console = Console(safe_box=True) if _HAS_RICH else None


def _log(level: int, msg: str, **extra: Any) -> None:
    logger.log(level, msg, extra={"extra_fields": extra} if extra else {})


def log_header(title: str, subtitle: Optional[str] = None):
    """Log an application banner."""
    if _HAS_RICH and console is not None and os.getenv("LOG_FORMAT", "json").lower() != "json":
        text = Text(title, style="bold cyan")
        if subtitle:
            text.append(f"\n{subtitle}", style="dim white")
        console.print(Panel(text, border_style="cyan", expand=False))
    else:
        _log(logging.INFO, f"{title} | {subtitle or ''}".strip(" |"), event="header")


def log_info(msg: str, **extra: Any):
    _log(logging.INFO, msg, **extra)


def log_success(msg: str, **extra: Any):
    _log(logging.INFO, msg, status="success", **extra)


def log_warning(msg: str, **extra: Any):
    _log(logging.WARNING, msg, **extra)


def log_error(msg: str, **extra: Any):
    _log(logging.ERROR, msg, **extra)


def log_risk_gate(gate_name: str, approved: bool, reason: str):
    """Log deterministic risk gate evaluation cleanly in JSON or console."""
    _log(
        logging.INFO if approved else logging.WARNING,
        f"{gate_name}: {reason}",
        event="risk_gate",
        gate_name=gate_name,
        approved=approved,
    )


def log_trade_proposal(candidate: Dict[str, Any], status: str, contracts: int):
    """Log structured summary of an options trade candidate."""
    if _HAS_RICH and console is not None and os.getenv("LOG_FORMAT", "json").lower() != "json":
        table = Table(title=f"Trade Setup: {candidate.get('symbol')} {candidate.get('strategy_type')}", show_header=True)
        for col in ["Symbol", "Strategy", "Expiry (DTE)", "Net Credit", "Max Loss", "Contracts", "Status"]:
            table.add_column(col)
        table.add_row(
            str(candidate.get("symbol")),
            str(candidate.get("strategy_type")),
            f"{candidate.get('expiration')} ({candidate.get('dte')}d)",
            f"${candidate.get('net_credit', 0):.2f}",
            f"${candidate.get('max_loss', 0):.2f}",
            str(contracts),
            status,
        )
        console.print(table)
    else:
        _log(
            logging.INFO,
            f"Trade proposal {status}: {candidate.get('symbol')} {candidate.get('strategy_type')}",
            event="trade_proposal",
            symbol=candidate.get("symbol"),
            strategy_type=candidate.get("strategy_type"),
            contracts=contracts,
            net_credit=candidate.get("net_credit"),
            max_loss=candidate.get("max_loss"),
            status=status,
        )
