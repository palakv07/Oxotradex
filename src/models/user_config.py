"""User configuration model and CRUD helpers.

The project previously stored user‑specific settings inside ``UserConnectionConfig``.
For clearer separation of concerns we introduce a dedicated ``UserConfig`` table
that holds the tradable universe and arbitrary risk parameters.  The table is
lightweight and can be extended without affecting other models.
"""

from __future__ import annotations

from sqlalchemy import JSON, String, Integer, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column

from src.models import Base


class UserConfig(Base):
    """SQLAlchemy model for per‑user configuration.

    * ``universe`` – list of ticker symbols the user is allowed to trade.
    * ``risk_params`` – free‑form JSON blob for risk‑related knobs (e.g.
      max‑risk‑pct, stop‑loss multiples, etc.).
    """

    __tablename__ = "user_config"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[str] = mapped_column(String(64), ForeignKey("users.id"), unique=True, nullable=False)
    universe: Mapped[list] = mapped_column(JSON, default=lambda: ["SPY", "QQQ", "IWM"])
    risk_params: Mapped[dict] = mapped_column(JSON, default=dict)

    def __repr__(self) -> str:  # pragma: no cover – debugging helper
        return f"<UserConfig user_id={self.user_id} universe={self.universe}>"
