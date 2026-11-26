"""Anomaly detection utilities for option‑market data.

This module provides a **statistical detector** that flags unusually high implied
volatility (IV) spikes for a given ticker. The implementation is deliberately
lightweight – it uses only ``numpy``/``pandas`` which are already part of the
project's dependencies. The detector can be instantiated with a multiplier
(default ``3``) that defines how many times the recent average IV a current IV
must exceed to be considered an anomaly.

Typical usage::

    from src.services.anomaly_detection import AnomalyDetector
    detector = AnomalyDetector()
    result = detector.detect(symbol="SPY", iv_series=my_iv_series)
    if result["is_anomaly"]:
        ...  # take action (e.g., notification, risk gate)

The detector is pure‑Python and has no external side‑effects, making it easy to
unit‑test.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, Iterable, List

import numpy as np
import pandas as pd


@dataclass
class DetectionResult:
    """Result of an anomaly check.

    Attributes
    ----------
    symbol: str
        Ticker symbol that was examined.
    current_iv: float
        The most recent IV value.
    average_iv: float
        Average IV over the look‑back window.
    is_anomaly: bool
        ``True`` if ``current_iv`` exceeds ``average_iv`` by the configured
        multiplier.
    multiplier: float
        Configured threshold multiplier.
    """

    symbol: str
    current_iv: float
    average_iv: float
    is_anomaly: bool
    multiplier: float

    def as_dict(self) -> Dict[str, Any]:
        return {
            "symbol": self.symbol,
            "current_iv": self.current_iv,
            "average_iv": self.average_iv,
            "is_anomaly": self.is_anomaly,
            "multiplier": self.multiplier,
        }


class AnomalyDetector:
    """Detect unusual implied‑volatility spikes.

    The detector uses a simple statistical rule:
    ``current_iv > multiplier * average_iv`` over a configurable look‑back
    window (default 30 observations).  ``average_iv`` is the arithmetic mean of
    the supplied series, ignoring missing/NaN values.
    """

    def __init__(self, lookback: int = 30, multiplier: float = 3.0) -> None:
        self.lookback = lookback
        self.multiplier = multiplier

    # ---------------------------------------------------------------------
    # Helper utilities
    # ---------------------------------------------------------------------
    @staticmethod
    def _to_series(iv_series: Iterable[float] | pd.Series) -> pd.Series:
        """Convert the input to a ``pandas.Series`` of ``float`` values.

        Missing or non‑numeric entries are coerced to ``NaN`` and later dropped.
        """
        if isinstance(iv_series, pd.Series):
            return iv_series.astype(float)
        return pd.Series(list(iv_series), dtype=float)

    def _recent_window(self, series: pd.Series) -> pd.Series:
        """Return the most recent ``self.lookback`` values (excluding NaNs)."""
        cleaned = series.dropna()
        if cleaned.empty:
            return cleaned
        return cleaned.iloc[-self.lookback :]

    # ---------------------------------------------------------------------
    # Core detection logic
    # ---------------------------------------------------------------------
    def detect(self, symbol: str, iv_series: Iterable[float] | pd.Series) -> DetectionResult:
        """Detect whether the latest IV value is an outlier.

        Parameters
        ----------
        symbol: str
            Ticker symbol.
        iv_series: iterable or ``pd.Series``
            Historical IV values ordered from oldest to newest.

        Returns
        -------
        DetectionResult
            Dataclass containing the analysis outcome.
        """
        series = self._to_series(iv_series)
        if series.empty:
            # No data – cannot flag an anomaly.
            return DetectionResult(symbol, 0.0, 0.0, False, self.multiplier)

        recent = self._recent_window(series)
        if recent.empty:
            return DetectionResult(symbol, 0.0, 0.0, False, self.multiplier)

        current_iv = float(recent.iloc[-1])
        average_iv = float(recent.mean())
        is_anomaly = current_iv > self.multiplier * average_iv
        return DetectionResult(symbol, current_iv, average_iv, is_anomaly, self.multiplier)

    # ---------------------------------------------------------------------
    # Convenience wrapper returning a plain dict (useful for API responses)
    # ---------------------------------------------------------------------
    def detect_dict(self, symbol: str, iv_series: Iterable[float] | pd.Series) -> Dict[str, Any]:
        """Same as :meth:`detect` but returns a ``dict`` for JSON‑friendly output."""
        return self.detect(symbol, iv_series).as_dict()

    # ---------------------------------------------------------------------
    # Batch processing helper
    # ---------------------------------------------------------------------
    def batch_detect(self, data: Dict[str, Iterable[float] | pd.Series]) -> List[Dict[str, Any]]:
        """Run detection over multiple symbols.

        ``data`` maps ticker symbols to IV series.  Returns a list of result dicts.
        """
        results: List[Dict[str, Any]] = []
        for sym, series in data.items():
            results.append(self.detect_dict(sym, series))
        return results
