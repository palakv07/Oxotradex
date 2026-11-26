"""Advanced analytical utilities for Oxotradex.

This module contains:
- ML‑powered regime detection (RandomForest) – ``AdvancedRegimeDetector``.
- Dynamic spread width calculation based on implied volatility rank and ATR.
- Volatility term‑structure analysis.
- Event‑avoidance check for earnings/FOMC/etc.

All functions are pure Python and can be imported from ``src.services.advanced_analysis``.
"""

from __future__ import annotations

import os
import pickle
from datetime import date
from pathlib import Path
from typing import Any, Dict

import numpy as np
from sklearn.ensemble import RandomForestClassifier

# -----------------------------------------------------------------------------
# 1️⃣ Advanced Regime Detector (ML‑powered)
# -----------------------------------------------------------------------------
_MODEL_PATH = Path(__file__).with_name("advanced_regime_model.pkl")


class AdvancedRegimeDetector:
    """RandomForest‑based market regime classifier.

    Expected labels:
        0 – BEARISH
        1 – NEUTRAL
        2 – BULLISH
    """

    def __init__(self) -> None:
        if _MODEL_PATH.exists():
            with open(_MODEL_PATH, "rb") as f:
                self.model: RandomForestClassifier = pickle.load(f)
        else:
            self.model = RandomForestClassifier(n_estimators=100, random_state=42)
        self._is_fitted = getattr(self.model, "estimators_", None) is not None

    # ----- Feature extraction ------------------------------------------------
    @staticmethod
    def _calc_skewness(returns: np.ndarray) -> float:
        if returns.size == 0:
            return 0.0
        return float(((returns - returns.mean()) ** 3).mean() / (returns.std() ** 3 + 1e-9))

    @staticmethod
    def _calc_kurtosis(returns: np.ndarray) -> float:
        if returns.size == 0:
            return 0.0
        return float(((returns - returns.mean()) ** 4).mean() / (returns.var() ** 2 + 1e-9))

    @staticmethod
    def _calc_hurst(prices: np.ndarray) -> float:
        if len(prices) < 2:
            return 0.5
        lags = range(2, min(100, len(prices) // 2))
        rs = []
        for lag in lags:
            chunked = prices[: len(prices) - len(prices) % lag].reshape(-1, lag)
            means = chunked.mean(axis=1, keepdims=True)
            devs = chunked - means
            cumdev = np.cumsum(devs, axis=1)
            r = cumdev.max(axis=1) - cumdev.min(axis=1)
            s = np.sqrt(((devs) ** 2).mean(axis=1))
            rs.append(r / (s + 1e-9))
        if not rs:
            return 0.5
        return float(np.log(np.mean(rs)) / np.log(np.mean(list(lags))))

    def extract_features(self, prices: np.ndarray) -> np.ndarray:
        if prices.size < 2:
            return np.zeros(5)
        returns = np.diff(prices) / prices[:-1]
        return np.array(
            [
                np.mean(returns),
                np.std(returns),
                self._calc_skewness(returns),
                self._calc_kurtosis(returns),
                self._calc_hurst(prices),
            ]
        )

    # ----- Model lifecycle ---------------------------------------------------
    def train(self, X: np.ndarray, y: np.ndarray) -> None:
        self.model.fit(X, y)
        self._is_fitted = True

    def save(self, path: Path | str = _MODEL_PATH) -> None:
        with open(path, "wb") as f:
            pickle.dump(self.model, f)
        self._is_fitted = True

    # ----- Prediction --------------------------------------------------------
    def predict_regime(self, prices: np.ndarray) -> str:
        if not self._is_fitted:
            # Simple fallback based on price direction
            if prices.size < 2:
                return "NEUTRAL"
            return "BULLISH" if prices[-1] > prices[0] else "BEARISH"
        feats = self.extract_features(prices).reshape(1, -1)
        pred = self.model.predict(feats)[0]
        return ["BEARISH", "NEUTRAL", "BULLISH"][int(pred)]

    def __call__(self, prices: np.ndarray) -> str:
        return self.predict_regime(prices)

# -----------------------------------------------------------------------------
# 2️⃣ Dynamic Spread Width Based on IV Rank & ATR
# -----------------------------------------------------------------------------
def calculate_optimal_spread_width(current_price: float, iv_rank: float, atr: float) -> float:
    """Return an optimal spread width.

    - ``iv_rank`` is expressed as a percentile (0‑100).
    - ``atr`` is the Average True Range (absolute price units).
    """
    base_width = max(0.01 * current_price, atr)  # ensure minimum width covers volatility
    if iv_rank > 50:
        return base_width * 1.5
    if iv_rank < 20:
        return base_width * 0.75
    return base_width

# -----------------------------------------------------------------------------
# 3️⃣ Volatility Term Structure Analysis
# -----------------------------------------------------------------------------
def analyze_vol_term_structure(symbol: str, get_iv_func) -> Dict[str, Any]:
    """Analyze implied‑volatility term structure.

    ``get_iv_func`` should be a callable ``(symbol: str, dte: int) -> float``
    returning the IV for the given days‑to‑expiry.
    """
    short_iv = get_iv_func(symbol, dte=30)
    long_iv = get_iv_func(symbol, dte=90)
    term = "CONTANGO" if short_iv < long_iv else "BACKWARDATION"
    return {
        "term_structure": term,
        "iv_ratio": short_iv / long_iv if long_iv else float("inf"),
        "favorable_for_selling": short_iv < long_iv,
    }

# -----------------------------------------------------------------------------
# 4️⃣ Event Detection (Earnings / FOMC etc.)
# -----------------------------------------------------------------------------
def avoid_events(symbol: str, expiry_date: date, get_events_func) -> bool:
    """Return ``True`` if it is safe to trade the option (no nearby events).

    ``get_events_func`` must return an iterable of objects with ``date`` attribute.
    The function rejects trades when an event occurs within 7 days of expiry.
    """
    events = get_events_func(symbol)
    for ev in events:
        if ev.date < expiry_date:
            days = (ev.date - date.today()).days
            if days < 7:
                return False
    return True
