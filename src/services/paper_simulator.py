"""Paper‑trading simulator for Oxotradex.

The simulator provides deterministic fill‑price and commission calculations
that mimic live broker behavior while keeping the code side‑effect free. It is
used by the execution engine when ``settings.PAPER`` is ``True``.
"""

import asyncio
from datetime import datetime
from typing import Any, Dict

from src.config import get_settings


class PaperTradingSimulator:
    """Simple deterministic fill calculator.

    Attributes
    ----------
    slippage_pct: float
        Fraction of market price added/subtracted to simulate slippage.
    commission_per_contract: float
        Fixed commission charged per options contract.
    """

    def __init__(self) -> None:
        settings = get_settings()
        self.slippage_pct = getattr(settings, "PAPER_SLIPPAGE_PCT", 0.001)
        self.commission_per_contract = getattr(
            settings, "PAPER_COMMISSION_PER_CONTRACT", 0.65
        )

    async def simulate_fill(self, side: str, market_price: float, contracts: int) -> Dict[str, Any]:
        """Calculate a simulated fill.

        Parameters
        ----------
        side: str
            ``"BUY"`` or ``"SELL"`` – case‑insensitive.
        market_price: float
            Current market price of the underlying option.
        contracts: int
            Number of contracts to fill.

        Returns
        -------
        dict
            ``{"price": float, "commission": float, "timestamp": str}``
        """
        # Normalise side
        side = side.upper()
        if side not in {"BUY", "SELL"}:
            raise ValueError("side must be 'BUY' or 'SELL'")

        # Apply slippage
        if side == "BUY":
            fill_price = market_price * (1 + self.slippage_pct)
        else:
            fill_price = market_price * (1 - self.slippage_pct)

        commission = self.commission_per_contract * contracts

        return {
            "price": round(fill_price, 4),
            "commission": round(commission, 4),
            "timestamp": datetime.utcnow().isoformat() + "Z",
        }
