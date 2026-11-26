"""Quantitative hot-path wrapper using compiled Rust (oxotradex_core) with pure-Python fallback."""

import math
from typing import List, Tuple

try:
    import oxotradex_core as _rust_core  # type: ignore[import-not-found]
    RUST_BACKEND_ACTIVE = True
except ImportError:
    _rust_core = None
    RUST_BACKEND_ACTIVE = False


def _norm_cdf(x: float) -> float:
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def _norm_pdf(x: float) -> float:
    return math.exp(-0.5 * x * x) / math.sqrt(2.0 * math.pi)


def calculate_ema(prices: List[float], period: int) -> float:
    """Compute Exponential Moving Average (Rust hot path when compiled)."""
    if RUST_BACKEND_ACTIVE and _rust_core is not None:
        return float(_rust_core.calculate_ema(prices, period))
    if not prices or period <= 0:
        return 0.0
    multiplier = 2.0 / (period + 1.0)
    ema = float(prices[0])
    for p in prices[1:]:
        ema = (float(p) - ema) * multiplier + ema
    return ema


def calculate_rsi(prices: List[float], period: int = 14) -> float:
    """Compute Relative Strength Index (Rust hot path when compiled)."""
    if RUST_BACKEND_ACTIVE and _rust_core is not None:
        return float(_rust_core.calculate_rsi(prices, period))
    if len(prices) <= period or period <= 0:
        return 50.0
    deltas = [prices[i] - prices[i - 1] for i in range(1, len(prices))]
    gains = [d if d > 0 else 0.0 for d in deltas]
    losses = [-d if d < 0 else 0.0 for d in deltas]

    avg_gain = sum(gains[:period]) / period
    avg_loss = sum(losses[:period]) / period
    for i in range(period, len(deltas)):
        avg_gain = (avg_gain * (period - 1) + gains[i]) / period
        avg_loss = (avg_loss * (period - 1) + losses[i]) / period

    if avg_loss == 0:
        return 100.0
    rs = avg_gain / avg_loss
    return 100.0 - (100.0 / (1.0 + rs))


def calculate_historical_volatility(prices: List[float], period: int = 20) -> float:
    """Compute annualized historical volatility (Rust hot path when compiled)."""
    if RUST_BACKEND_ACTIVE and _rust_core is not None:
        return float(_rust_core.calculate_historical_volatility(prices, period))
    if len(prices) <= period or period < 2:
        return 0.15
    subset = prices[-period:]
    log_returns = [
        math.log(subset[i] / subset[i - 1])
        for i in range(1, len(subset))
        if subset[i - 1] > 0 and subset[i] > 0
    ]
    if len(log_returns) < 2:
        return 0.15
    mean = sum(log_returns) / len(log_returns)
    var = sum((r - mean) ** 2 for r in log_returns) / (len(log_returns) - 1)
    return math.sqrt(var) * math.sqrt(252)


def black_scholes_greeks(
    spot: float,
    strike: float,
    time_years: float,
    rate: float,
    volatility: float,
    is_call: bool = True,
) -> Tuple[float, float, float, float, float]:
    """Return (price, delta, gamma, theta_daily, vega_1pct)."""
    if RUST_BACKEND_ACTIVE and _rust_core is not None:
        return tuple(_rust_core.black_scholes_greeks(spot, strike, time_years, rate, volatility, is_call))  # type: ignore[return-value]

    if spot <= 0 or strike <= 0 or time_years <= 0 or volatility <= 0:
        intrinsic = max(0.0, spot - strike) if is_call else max(0.0, strike - spot)
        delta = (1.0 if spot > strike else 0.0) if is_call else (-1.0 if spot < strike else 0.0)
        return (intrinsic, delta, 0.0, 0.0, 0.0)

    sqrt_t = math.sqrt(time_years)
    d1 = (math.log(spot / strike) + (rate + 0.5 * volatility * volatility) * time_years) / (volatility * sqrt_t)
    d2 = d1 - volatility * sqrt_t
    disc = math.exp(-rate * time_years)
    pdf_d1 = _norm_pdf(d1)

    if is_call:
        price = spot * _norm_cdf(d1) - strike * disc * _norm_cdf(d2)
        delta = _norm_cdf(d1)
        theta_annual = -(spot * pdf_d1 * volatility) / (2.0 * sqrt_t) - rate * strike * disc * _norm_cdf(d2)
    else:
        price = strike * disc * _norm_cdf(-d2) - spot * _norm_cdf(-d1)
        delta = _norm_cdf(d1) - 1.0
        theta_annual = -(spot * pdf_d1 * volatility) / (2.0 * sqrt_t) + rate * strike * disc * _norm_cdf(-d2)

    gamma = pdf_d1 / (spot * volatility * sqrt_t)
    return (price, delta, gamma, theta_annual / 365.0, (spot * pdf_d1 * sqrt_t) / 100.0)


def kelly_position_size(
    win_rate: float,
    avg_win: float,
    avg_loss: float,
    equity: float,
    max_loss_per_contract: float,
    kelly_fraction: float = 0.25,
    max_equity_risk_pct: float = 0.03,
) -> int:
    """Compute fractional Kelly contracts bounded by deterministic equity risk cap."""
    if RUST_BACKEND_ACTIVE and _rust_core is not None:
        return int(
            _rust_core.kelly_position_size(
                win_rate, avg_win, avg_loss, equity, max_loss_per_contract, kelly_fraction, max_equity_risk_pct
            )
        )
    if avg_loss <= 0 or equity <= 0 or max_loss_per_contract <= 0:
        return 0
    win_loss_ratio = avg_win / abs(avg_loss)
    if win_loss_ratio <= 0:
        return 0
    kelly_pct = max(0.0, win_rate - ((1.0 - win_rate) / win_loss_ratio))
    adjusted_pct = min(kelly_pct * kelly_fraction, max_equity_risk_pct)
    return max(0, int((equity * adjusted_pct) // max_loss_per_contract))
