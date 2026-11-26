"""Historical Backtesting Engine for Oxotradex Options Credit Spreads."""

import math
from datetime import date, timedelta
from typing import Any, Dict, List, Optional

from src.alpaca_client import AlpacaClient
from src.config import Settings, get_settings
from src.quant_core import black_scholes_greeks, calculate_historical_volatility
from src.strategy import StrategyEngine


class OptionsBacktester:
    """Simulates defined-risk credit spread performance on historical price series."""

    def __init__(self, settings: Optional[Settings] = None):
        self.settings = settings or get_settings()
        self.client = AlpacaClient(self.settings)
        self.strategy = StrategyEngine(self.client, self.settings)

    def run_backtest(
        self,
        symbol: str = "SPY",
        lookback_days: int = 180,
        initial_capital: float = 100000.0,
        contracts: int = 2,
    ) -> Dict[str, Any]:
        """Run historical credit-spread backtest and compute Sharpe, max drawdown, and win rate."""
        bars = self.client.get_stock_price_history(symbol, days=max(lookback_days, 90))
        closes = [b["close"] for b in bars]
        if len(closes) < 60:
            return {
                "symbol": symbol,
                "trades_count": 0,
                "win_rate": 0.0,
                "total_return_dollars": 0.0,
                "total_return_pct": 0.0,
                "sharpe_ratio": 0.0,
                "max_drawdown_pct": 0.0,
                "profit_factor": 0.0,
                "equity_curve": [],
            }

        equity = initial_capital
        peak_equity = initial_capital
        max_drawdown = 0.0
        trade_pnls: List[float] = []
        equity_curve: List[Dict[str, Any]] = []

        # Step through history in 14-day option management cycles
        step = 14
        spread_width = 5.0 if closes[-1] > 300 else 2.0
        for idx in range(50, len(closes) - step, step):
            window = closes[: idx + 1]
            spot_entry = window[-1]
            spot_exit = closes[idx + step]
            hv = max(0.12, calculate_historical_volatility(window, 20))

            # Estimate 28-DTE short put at ~20 delta (approx 3.5% OTM) and long put 1 width lower
            short_strike = round((spot_entry * 0.965) / spread_width) * spread_width
            long_strike = short_strike - spread_width
            short_p_entry = black_scholes_greeks(spot_entry, short_strike, 28 / 365, 0.04, hv, False)[0]
            long_p_entry = black_scholes_greeks(spot_entry, long_strike, 28 / 365, 0.04, hv, False)[0]
            entry_credit = max(0.20, round(short_p_entry - long_p_entry, 2))

            short_p_exit = black_scholes_greeks(spot_exit, short_strike, 14 / 365, 0.04, hv, False)[0]
            long_p_exit = black_scholes_greeks(spot_exit, long_strike, 14 / 365, 0.04, hv, False)[0]
            exit_cost = max(0.01, round(short_p_exit - long_p_exit, 2))

            # Enforce Take-Profit (50%) and Stop-Loss (2.0x credit)
            if exit_cost <= entry_credit * (1.0 - self.settings.TAKE_PROFIT_PCT):
                exit_cost = entry_credit * (1.0 - self.settings.TAKE_PROFIT_PCT)
            elif exit_cost >= entry_credit * self.settings.STOP_LOSS_MULTIPLE:
                exit_cost = min(spread_width, entry_credit * self.settings.STOP_LOSS_MULTIPLE)

            pnl = (entry_credit - exit_cost) * contracts * 100.0
            trade_pnls.append(pnl)
            equity += pnl
            peak_equity = max(peak_equity, equity)
            dd = (equity - peak_equity) / peak_equity if peak_equity > 0 else 0.0
            max_drawdown = min(max_drawdown, dd)

            sim_date = (date.today() - timedelta(days=len(closes) - idx)).isoformat()
            equity_curve.append({"date": sim_date, "equity": round(equity, 2), "trade_pnl": round(pnl, 2)})

        wins = [p for p in trade_pnls if p > 0]
        losses = [p for p in trade_pnls if p < 0]
        win_rate = (len(wins) / len(trade_pnls)) if trade_pnls else 0.0

        if len(trade_pnls) > 1:
            mean_pnl = sum(trade_pnls) / len(trade_pnls)
            var_pnl = sum((p - mean_pnl) ** 2 for p in trade_pnls) / (len(trade_pnls) - 1)
            std_pnl = math.sqrt(var_pnl)
            sharpe = (mean_pnl / std_pnl) * math.sqrt(26) if std_pnl > 0 else 0.0
        else:
            sharpe = 0.0

        gross_profit = sum(wins)
        gross_loss = abs(sum(losses))
        profit_factor = (gross_profit / gross_loss) if gross_loss > 0 else (gross_profit if gross_profit > 0 else 0.0)

        return {
            "symbol": symbol,
            "trades_count": len(trade_pnls),
            "win_rate": round(win_rate * 100.0, 2),
            "total_return_dollars": round(equity - initial_capital, 2),
            "total_return_pct": round(((equity - initial_capital) / initial_capital) * 100.0, 2),
            "sharpe_ratio": round(sharpe, 2),
            "max_drawdown_pct": round(abs(max_drawdown) * 100.0, 2),
            "profit_factor": round(profit_factor, 2),
            "equity_curve": equity_curve,
        }
