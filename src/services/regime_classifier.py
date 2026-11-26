"""Regime classifier (sklearn‑based).

This module provides a thin wrapper around ``sklearn.ensemble.RandomForestClassifier``
that can be used to classify market regimes (e.g. *bearish*, *neutral*, *bullish*).
It is intentionally lightweight – the project does not ship a pre‑trained model;
the class can be instantiated, trained on user‑supplied data and persisted to disk
via ``joblib``.  When no model is available a deterministic fallback based on price
trend is used so the rest of the codebase can continue to operate without optional
runtime dependencies.
"""

from __future__ import annotations

import pathlib
from pathlib import Path
from typing import Any, Optional

import numpy as np

# ``sklearn`` is an optional dependency – the import is guarded so the package can be
# imported even when the library is not installed (e.g. in minimal CI environments).
try:
    from sklearn.ensemble import RandomForestClassifier  # type: ignore
    import joblib  # type: ignore
    _SKLEARN_AVAILABLE = True
except Exception:  # pragma: no cover – import failure is handled at runtime
    RandomForestClassifier = None  # type: ignore
    joblib = None  # type: ignore
    _SKLEARN_AVAILABLE = False


class RegimeClassifier:
    """Simple RandomForest‑based market‑regime classifier.

    The classifier expects a *feature matrix* ``X`` of shape ``(n_samples, n_features)``
    and a label vector ``y`` with integer values ``0`` = *BEARISH*, ``1`` = *NEUTRAL*,
    ``2`` = *BULLISH*.

    If scikit‑learn is unavailable the instance behaves as an *unfitted* model and
    falls back to a price‑direction heuristic in :meth:`predict`.
    """

    _MODEL_PATH = Path(__file__).with_name("regime_classifier.pkl")

    def __init__(self, model_path: Optional[Path | str] = None) -> None:
        self.model_path: Path = Path(model_path) if model_path else self._MODEL_PATH
        self._is_fitted: bool = False
        if _SKLEARN_AVAILABLE and self.model_path.exists():
            try:
                self.model: RandomForestClassifier = joblib.load(self.model_path)  # type: ignore[arg-type]
                self._is_fitted = True
            except Exception:
                # Corrupt / incompatible file – start unfitted.
                self.model = RandomForestClassifier(n_estimators=100, random_state=42)  # type: ignore[assignment]
        else:
            # Placeholder – will be replaced once ``train`` is called.
            self.model = RandomForestClassifier(n_estimators=100, random_state=42) if _SKLEARN_AVAILABLE else None  # type: ignore[assignment]

    # ---------------------------------------------------------------------
    # Model lifecycle
    # ---------------------------------------------------------------------
    def train(self, X: np.ndarray, y: np.ndarray) -> None:
        """Fit the RandomForest model.

        Parameters
        ----------
        X: np.ndarray
            Feature matrix (``shape = (n_samples, n_features)``).
        y: np.ndarray
            Integer label vector with values 0‑2.
        """
        if not _SKLEARN_AVAILABLE:
            raise RuntimeError("scikit‑learn is required for training RegimeClassifier")
        self.model.fit(X, y)  # type: ignore[union-attr]
        self._is_fitted = True

    def save(self, path: Optional[Path | str] = None) -> None:
        """Persist the trained model to ``path`` (default ``self.model_path``)."""
        if not _SKLEARN_AVAILABLE:
            raise RuntimeError("scikit‑learn is required for saving RegimeClassifier")
        target = Path(path) if path else self.model_path
        target.parent.mkdir(parents=True, exist_ok=True)
        joblib.dump(self.model, target)  # type: ignore[arg-type]
        self._is_fitted = True

    # ---------------------------------------------------------------------
    # Prediction helpers
    # ---------------------------------------------------------------------
    @staticmethod
    def _fallback_regime(prices: np.ndarray) -> str:
        """Very simple deterministic fallback based on price direction.

        Returns ``"BULLISH"`` if the series is increasing, ``"BEARISH"`` if decreasing,
        otherwise ``"NEUTRAL"``.
        """
        if prices.size < 2:
            return "NEUTRAL"
        return "BULLISH" if prices[-1] > prices[0] else "BEARISH"

    def predict(self, X: np.ndarray) -> np.ndarray:
        """Predict regime labels for each row in ``X``.

        Returns an ``np.ndarray`` of integer labels (0‑2).  If the model has not been
        fitted a fallback heuristic based on the *first* column (assumed to be price)
        is applied row‑wise.
        """
        if self._is_fitted and _SKLEARN_AVAILABLE:
            return self.model.predict(X)  # type: ignore[union-attr]
        # Fallback – treat first column as price series.
        prices = X[:, 0]
        return np.vectorize(self._fallback_regime)(prices)  # type: ignore[return-value]

    def __call__(self, X: np.ndarray) -> np.ndarray:
        """Convenient shortcut for ``self.predict``.
        """
        return self.predict(X)

    # ---------------------------------------------------------------------
    # Utility: human‑readable label mapping
    # ---------------------------------------------------------------------
    @staticmethod
    def label_to_str(label: int | str) -> str:
        mapping = {0: "BEARISH", 1: "NEUTRAL", 2: "BULLISH"}
        if isinstance(label, int):
            return mapping.get(label, "UNKNOWN")
        return label.upper()
