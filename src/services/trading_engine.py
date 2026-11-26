"""TradingEngine refactored for dependency injection.

The original implementation tightly coupled concrete ``Database`` and ``AlpacaClient``
instances inside the engine.  This version receives abstract interfaces defined in
``src.interfaces`` which makes the engine testable and interchangeable.

Only the minimal functionality required by the current codebase is provided –
fetching account information and current positions in an asynchronous fashion.
Additional methods can be added later without changing the constructor signature.
"""

from __future__ import annotations

import asyncio
from typing import Any, Dict

from src.interfaces import DatabaseInterface, BrokerInterface


class TradingEngine:
    """Core trading loop that is fully decoupled via DI.

    Parameters
    ----------
    db: DatabaseInterface
        Persistence layer used for user configuration, trade storage, etc.
    broker: BrokerInterface
        Asynchronous brokerage client (e.g., Alpaca).
    """

    def __init__(self, db: DatabaseInterface, broker: BrokerInterface) -> None:
        self.db = db
        self.broker = broker

    async def run_cycle(self) -> Dict[str, Any]:
        """Execute a single trading cycle.

        The method demonstrates the async pattern introduced in the design
        documentation – it concurrently fetches account information and open
        positions using ``asyncio.gather``.
        """
        # ``broker`` methods are expected to be async; ``db`` calls can be sync.
        account, positions = await asyncio.gather(
            self.broker.get_account_info(),
            self.broker.get_positions(),
        )
        return {"account": account, "positions": positions}

    # ---------------------------------------------------------------------
    # Synchronous wrapper (useful for legacy call‑sites that are not async)
    # ---------------------------------------------------------------------
    def run_cycle_sync(self) -> Dict[str, Any]:
        """Run the async ``run_cycle`` in an event loop for callers that cannot ``await``.
        """
        return asyncio.run(self.run_cycle())
