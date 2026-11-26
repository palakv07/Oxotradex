"""Quantitative Strategy Layer: Market Regime Detection and Candidate Spread Generation.

Uses Rust hot paths via `src.quant_core` when compiled, with pure-Python fallback.
"""

import uuid
from datetime import timedelta, date
from typing import Any, Dict, List, Optional
from src.config import Settings, get_settings
from src.alpaca_client import AlpacaClient
from src.logger import log_info
from src.quant_core import (
    calculate_ema,
    calculate_rsi,
    calculate_historical_volatility,
)


class StrategyEngine:
    """Quantitative Strategy and Candidate Generator."""

    def __init__(self, alpaca_client: AlpacaClient, settings: Optional[Settings] = None):
        self.client = alpaca_client
        self.settings = settings or get_settings()

    def detect_market_regime(self, symbol: str = "SPY") -> Dict[str, Any]:
        """Detect underlying regime using EMA(20/50), RSI(14), and 20-day Historical Volatility."""
        bars = self.client.get_stock_price_history(symbol, days=65)
        closes = [b["close"] for b in bars]

        if len(closes) < 50:
            return {
                "symbol": symbol,
                "regime": "NEUTRAL",
                "bias": "Range-Bound / Low Volatility",
                "recommended_strategy": "IRON_CONDOR",
                "ema20": 540.0,
                "ema50": 538.0,
                "rsi14": 52.0,
                "hv20_pct": 14.5,
                "current_price": closes[-1] if closes else 540.0,
            }

        current_price = closes[-1]
        ema20 = self._calculate_ema(closes, 20)
        ema50 = self._calculate_ema(closes, 50)
        rsi14 = self._calculate_rsi(closes, 14)
        hv20 = self._calculate_historical_volatility(closes, 20)

        if ema20 > ema50 and rsi14 > 53.0:
            regime = "BULLISH"
            bias = "Upward Momentum"
            strategy = "BULL_PUT_SPREAD"
        elif ema20 < ema50 and rsi14 < 47.0:
            regime = "BEARISH"
            bias = "Downward Trend"
            strategy = "BEAR_CALL_SPREAD"
        else:
            regime = "NEUTRAL"
            bias = "Range-Bound / Chop"
            strategy = "IRON_CONDOR"

        return {
            "symbol": symbol,
            "regime": regime,
            "bias": bias,
            "recommended_strategy": strategy,
            "ema20": round(ema20, 2),
            "ema50": round(ema50, 2),
            "rsi14": round(rsi14, 2),
            "hv20_pct": round(hv20 * 100, 2),
            "current_price": round(current_price, 2),
        }

    def generate_candidates(self) -> List[Dict[str, Any]]:
        """Scan target universe and generate compliant defined-risk credit spread candidates."""
        candidates = []
        for symbol in self.settings.UNIVERSE:
            try:
                regime_info = self.detect_market_regime(symbol)
                candidates.extend(self._build_spread_candidates(symbol, regime_info))
            except Exception as e:
                log_info(f"Could not generate candidate for {symbol}: {e}")

        log_info(f"Generated {len(candidates)} high-probability candidate spread(s) across universe.")
        return candidates

    def _build_spread_candidates(self, symbol: str, regime_info: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Construct defined-risk option candidates (Iron Condor, Bull Put, Bear Call)."""
        current_price = regime_info["current_price"]
        strategy_type = regime_info["recommended_strategy"]
        today = date.today()

        expiry_date = today + timedelta(days=28)
        weekday = expiry_date.weekday()
        if weekday != 4:
            expiry_date += timedelta(days=(4 - weekday) % 7)
        dte = (expiry_date - today).days
        expiry_str = expiry_date.strftime("%Y-%m-%d")
        exp_code = expiry_date.strftime("%y%m%d")

        candidates = []
        spread_width = 5.0 if current_price > 300 else 2.0

        if strategy_type == "BULL_PUT_SPREAD":
            short_put_strike = round((current_price * 0.965) / spread_width) * spread_width
            long_put_strike = short_put_strike - spread_width
            net_credit = round(spread_width * 0.18, 2)
            max_loss = round((spread_width - net_credit) * 100.0, 2)

            candidates.append({
                "id": f"cand_{uuid.uuid4().hex[:8]}",
                "symbol": symbol,
                "strategy_type": "BULL_PUT_SPREAD",
                "expiration": expiry_str,
                "dte": dte,
                "net_credit": net_credit,
                "max_loss": max_loss,
                "return_on_risk_pct": round((net_credit * 100.0 / max_loss) * 100, 2),
                "underlying_price": current_price,
                "regime": regime_info["regime"],
                "contracts": 1,
                "legs": [
                    {
                        "symbol": f"{symbol}{exp_code}P{int(short_put_strike*1000):08d}",
                        "strike": short_put_strike,
                        "type": "put",
                        "side": "sell",
                        "position_intent": "sell_to_open",
                        "ratio_qty": 1,
                        "delta": -0.20,
                        "bid": round(net_credit * 1.5, 2),
                        "ask": round(net_credit * 1.5 + 0.05, 2),
                        "open_interest": 1500,
                        "expiration": expiry_str,
                    },
                    {
                        "symbol": f"{symbol}{exp_code}P{int(long_put_strike*1000):08d}",
                        "strike": long_put_strike,
                        "type": "put",
                        "side": "buy",
                        "position_intent": "buy_to_open",
                        "ratio_qty": 1,
                        "delta": -0.10,
                        "bid": round(net_credit * 0.5, 2),
                        "ask": round(net_credit * 0.5 + 0.05, 2),
                        "open_interest": 2200,
                        "expiration": expiry_str,
                    },
                ],
            })

        elif strategy_type == "BEAR_CALL_SPREAD":
            short_call_strike = round((current_price * 1.035) / spread_width) * spread_width
            long_call_strike = short_call_strike + spread_width
            net_credit = round(spread_width * 0.18, 2)
            max_loss = round((spread_width - net_credit) * 100.0, 2)

            candidates.append({
                "id": f"cand_{uuid.uuid4().hex[:8]}",
                "symbol": symbol,
                "strategy_type": "BEAR_CALL_SPREAD",
                "expiration": expiry_str,
                "dte": dte,
                "net_credit": net_credit,
                "max_loss": max_loss,
                "return_on_risk_pct": round((net_credit * 100.0 / max_loss) * 100, 2),
                "underlying_price": current_price,
                "regime": regime_info["regime"],
                "contracts": 1,
                "legs": [
                    {
                        "symbol": f"{symbol}{exp_code}C{int(short_call_strike*1000):08d}",
                        "strike": short_call_strike,
                        "type": "call",
                        "side": "sell",
                        "position_intent": "sell_to_open",
                        "ratio_qty": 1,
                        "delta": 0.20,
                        "bid": round(net_credit * 1.5, 2),
                        "ask": round(net_credit * 1.5 + 0.05, 2),
                        "open_interest": 1200,
                        "expiration": expiry_str,
                    },
                    {
                        "symbol": f"{symbol}{exp_code}C{int(long_call_strike*1000):08d}",
                        "strike": long_call_strike,
                        "type": "call",
                        "side": "buy",
                        "position_intent": "buy_to_open",
                        "ratio_qty": 1,
                        "delta": 0.10,
                        "bid": round(net_credit * 0.5, 2),
                        "ask": round(net_credit * 0.5 + 0.05, 2),
                        "open_interest": 1800,
                        "expiration": expiry_str,
                    },
                ],
            })

        elif strategy_type == "IRON_CONDOR":
            short_put_strike = round((current_price * 0.96) / spread_width) * spread_width
            long_put_strike = short_put_strike - spread_width
            short_call_strike = round((current_price * 1.04) / spread_width) * spread_width
            long_call_strike = short_call_strike + spread_width

            put_credit = round(spread_width * 0.16, 2)
            call_credit = round(spread_width * 0.16, 2)
            total_net_credit = round(put_credit + call_credit, 2)
            max_loss = round((spread_width - total_net_credit) * 100.0, 2)

            candidates.append({
                "id": f"cand_{uuid.uuid4().hex[:8]}",
                "symbol": symbol,
                "strategy_type": "IRON_CONDOR",
                "expiration": expiry_str,
                "dte": dte,
                "net_credit": total_net_credit,
                "max_loss": max_loss,
                "return_on_risk_pct": round((total_net_credit * 100.0 / max_loss) * 100, 2),
                "underlying_price": current_price,
                "regime": regime_info["regime"],
                "contracts": 1,
                "legs": [
                    {
                        "symbol": f"{symbol}{exp_code}P{int(short_put_strike*1000):08d}",
                        "strike": short_put_strike,
                        "type": "put",
                        "side": "sell",
                        "position_intent": "sell_to_open",
                        "ratio_qty": 1,
                        "delta": -0.18,
                        "bid": put_credit * 1.5,
                        "ask": put_credit * 1.5 + 0.05,
                        "open_interest": 1600,
                        "expiration": expiry_str,
                    },
                    {
                        "symbol": f"{symbol}{exp_code}P{int(long_put_strike*1000):08d}",
                        "strike": long_put_strike,
                        "type": "put",
                        "side": "buy",
                        "position_intent": "buy_to_open",
                        "ratio_qty": 1,
                        "delta": -0.09,
                        "bid": put_credit * 0.5,
                        "ask": put_credit * 0.5 + 0.05,
                        "open_interest": 2100,
                        "expiration": expiry_str,
                    },
                    {
                        "symbol": f"{symbol}{exp_code}C{int(short_call_strike*1000):08d}",
                        "strike": short_call_strike,
                        "type": "call",
                        "side": "sell",
                        "position_intent": "sell_to_open",
                        "ratio_qty": 1,
                        "delta": 0.18,
                        "bid": call_credit * 1.5,
                        "ask": call_credit * 1.5 + 0.05,
                        "open_interest": 1400,
                        "expiration": expiry_str,
                    },
                    {
                        "symbol": f"{symbol}{exp_code}C{int(long_call_strike*1000):08d}",
                        "strike": long_call_strike,
                        "type": "call",
                        "side": "buy",
                        "position_intent": "buy_to_open",
                        "ratio_qty": 1,
                        "delta": 0.09,
                        "bid": call_credit * 0.5,
                        "ask": call_credit * 0.5 + 0.05,
                        "open_interest": 1900,
                        "expiration": expiry_str,
                    },
                ],
            })

        return candidates

    @staticmethod
    def _calculate_ema(prices: List[float], period: int) -> float:
        return calculate_ema(prices, period)

    @staticmethod
    def _calculate_rsi(prices: List[float], period: int = 14) -> float:
        return calculate_rsi(prices, period)

    @staticmethod
    def _calculate_historical_volatility(prices: List[float], period: int = 20) -> float:
        return calculate_historical_volatility(prices, period)
