"""Interface definitions for dependency injection.

The project historically instantiated concrete ``Database`` and ``AlpacaClient``
objects directly inside the trading engine.  To enable loose coupling and easier
unit‑testing we introduce two *protocol* classes that describe the minimal API
required by the engine.

These protocols are deliberately small – they only expose the methods that the
engine currently calls.  Additional methods can be added later without breaking
existing implementations because any concrete class that provides the defined
attributes will satisfy the protocol (PEP 544).
"""

from __future__ import annotations

from typing import Protocol, Any, Dict, List, Optional


class DatabaseInterface(Protocol):
    """Protocol for the persistence layer used by the trading engine.

    The concrete implementation is :class:`src.db.Database`.  Only a subset of
    its public API is required for the engine – methods that read user‑specific
    configuration and fetch/open trades.
    """

    def get_user_config(self, user_id: str) -> Dict[str, Any]:
        """Return the configuration dictionary for ``user_id``.

        Expected keys include ``encrypted_alpaca_key`` and ``encrypted_alpaca_secret``.
        """
        ...

    def get_open_trades(self, user_id: Optional[str] = None) -> List[Dict[str, Any]]:
        """Return a list of open trade dictionaries for the given user (or all)."""
        ...

    # Additional methods can be added as the engine grows.


class BrokerInterface(Protocol):
    """Protocol for a brokerage client (e.g. Alpaca).

    The engine requires only a handful of async‑compatible calls for account
    information, positions and order placement.
    """

    async def get_account_info(self) -> Dict[str, Any]:
        ...

    async def get_positions(self) -> List[Dict[str, Any]]:
        ...

    async def place_order(self, symbol: str, qty: int, side: str, **kwargs: Any) -> Dict[str, Any]:
        """Place an order and return the broker's response dictionary."""
        ...
