"""Observability layer: Prometheus metrics + Sentry error tracking."""

from typing import Optional
from src.config import Settings, get_settings
from src.logger import log_info, log_warning

try:
    from prometheus_client import Counter, Gauge, Histogram, CONTENT_TYPE_LATEST, generate_latest
    _HAS_PROMETHEUS = True
except ImportError:
    _HAS_PROMETHEUS = False
    CONTENT_TYPE_LATEST = "text/plain; version=0.0.4; charset=utf-8"

try:
    import sentry_sdk
    from sentry_sdk.integrations.fastapi import FastApiIntegration
    _HAS_SENTRY = True
except ImportError:
    _HAS_SENTRY = False


class _NoOpMetric:
    def labels(self, *args, **kwargs):
        return self

    def inc(self, amount: float = 1.0):
        pass

    def set(self, value: float):
        pass

    def observe(self, value: float):
        pass


if _HAS_PROMETHEUS:
    HTTP_REQUESTS_TOTAL = Counter(
        "oxotradex_http_requests_total",
        "Total HTTP requests processed by FastAPI",
        ["method", "path", "status"],
    )
    HTTP_REQUEST_DURATION = Histogram(
        "oxotradex_http_request_duration_seconds",
        "HTTP request latency in seconds",
        ["method", "path"],
    )
    TRADES_EXECUTED_TOTAL = Counter(
        "oxotradex_trades_executed_total",
        "Total options spread trades executed",
        ["symbol", "strategy_type", "status"],
    )
    RISK_GATE_EVALUATIONS_TOTAL = Counter(
        "oxotradex_risk_gate_evaluations_total",
        "Deterministic risk gate outcomes",
        ["gate_name", "verdict"],
    )
    PORTFOLIO_EQUITY_GAUGE = Gauge("oxotradex_portfolio_equity_dollars", "Current portfolio equity in USD")
    DAILY_PNL_GAUGE = Gauge("oxotradex_daily_pnl_dollars", "Current daily PnL in USD")
    OPEN_POSITIONS_GAUGE = Gauge("oxotradex_open_positions_count", "Active open spread positions")
    KILL_SWITCH_GAUGE = Gauge("oxotradex_kill_switch_active", "1 if kill switch active else 0")
else:
    HTTP_REQUESTS_TOTAL = _NoOpMetric()
    HTTP_REQUEST_DURATION = _NoOpMetric()
    TRADES_EXECUTED_TOTAL = _NoOpMetric()
    RISK_GATE_EVALUATIONS_TOTAL = _NoOpMetric()
    PORTFOLIO_EQUITY_GAUGE = _NoOpMetric()
    DAILY_PNL_GAUGE = _NoOpMetric()
    OPEN_POSITIONS_GAUGE = _NoOpMetric()
    KILL_SWITCH_GAUGE = _NoOpMetric()


def init_sentry(settings: Optional[Settings] = None) -> bool:
    """Initialize Sentry SDK when SENTRY_DSN is configured."""
    cfg = settings or get_settings()
    if not cfg.SENTRY_DSN:
        return False
    if not _HAS_SENTRY:
        log_warning("SENTRY_DSN is set but sentry-sdk is not installed.")
        return False
    sentry_sdk.init(
        dsn=cfg.SENTRY_DSN,
        environment=cfg.APP_ENV,
        traces_sample_rate=cfg.SENTRY_TRACES_SAMPLE_RATE,
        integrations=[FastApiIntegration()],
    )
    log_info("Sentry error tracking initialized.", event="sentry_init")
    return True


def render_prometheus_metrics() -> tuple[bytes, str]:
    """Return serialized Prometheus exposition bytes and content type."""
    if _HAS_PROMETHEUS:
        return generate_latest(), CONTENT_TYPE_LATEST
    fallback = (
        "# HELP oxotradex_metrics_fallback Indicates prometheus_client is not installed\n"
        "# TYPE oxotradex_metrics_fallback gauge\n"
        "oxotradex_metrics_fallback 1\n"
    ).encode("utf-8")
    return fallback, CONTENT_TYPE_LATEST
