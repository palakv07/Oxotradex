"""CRUD helpers for the ``UserConfig`` model.

The helpers provide a thin service layer used throughout the codebase to fetch
and update per‑user configuration without exposing the raw SQLAlchemy session to
callers.  They rely on the ``Database`` class for session handling, but accept
any object that implements the same minimal interface (useful for tests).
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from src.models.user_config import UserConfig

# Import the concrete Database implementation for production use.
from src.db import Database


class UserConfigService:
    """Service class encapsulating CRUD operations for ``UserConfig``.

    Parameters
    ----------
    db: Database
        Instance of the persistence layer.  It can be a concrete ``Database``
        object or any object exposing a ``SessionLocal`` attribute compatible with
        SQLAlchemy sessions (e.g., a mocked DB in unit tests).
    """

    def __init__(self, db: Database) -> None:
        self.db = db

    # ---------------------------------------------------------------------
    # Helper to obtain a session (reused in all methods).
    # ---------------------------------------------------------------------
    def _session(self):
        return self.db.SessionLocal()

    # ---------------------------------------------------------------------
    # Create / get
    # ---------------------------------------------------------------------
    def get_or_create(self, user_id: str) -> UserConfig:
        """Return the existing ``UserConfig`` for ``user_id`` or create a default one.
        """
        with self._session() as session:
            cfg = session.get(UserConfig, {"user_id": user_id})  # type: ignore[arg-type]
            if cfg is None:
                cfg = UserConfig(user_id=user_id)
                session.add(cfg)
                session.commit()
                session.refresh(cfg)
            return cfg

    def get_universe(self, user_id: str) -> List[str]:
        cfg = self.get_or_create(user_id)
        return cfg.universe  # type: ignore[return-value]

    def set_universe(self, user_id: str, universe: List[str]) -> None:
        with self._session() as session:
            cfg = session.get(UserConfig, {"user_id": user_id})  # type: ignore[arg-type]
            if cfg is None:
                cfg = UserConfig(user_id=user_id, universe=universe)
                session.add(cfg)
            else:
                cfg.universe = universe
            session.commit()

    # ---------------------------------------------------------------------
    # Risk parameters (free‑form JSON)
    # ---------------------------------------------------------------------
    def get_risk_params(self, user_id: str) -> Dict[str, Any]:
        cfg = self.get_or_create(user_id)
        return cfg.risk_params or {}

    def update_risk_params(self, user_id: str, updates: Dict[str, Any]) -> None:
        """Merge ``updates`` into the existing ``risk_params`` JSON blob.
        """
        with self._session() as session:
            cfg = session.get(UserConfig, {"user_id": user_id})  # type: ignore[arg-type]
            if cfg is None:
                cfg = UserConfig(user_id=user_id, risk_params=updates)
                session.add(cfg)
            else:
                current = cfg.risk_params or {}
                current.update(updates)
                cfg.risk_params = current
            session.commit()

    # ---------------------------------------------------------------------
    # Utility to expose the whole config as a dict (useful for API responses)
    # ---------------------------------------------------------------------
    def as_dict(self, user_id: str) -> Dict[str, Any]:
        cfg = self.get_or_create(user_id)
        return {"user_id": cfg.user_id, "universe": cfg.universe, "risk_params": cfg.risk_params}
