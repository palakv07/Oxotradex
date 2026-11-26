"""Market data service using Alpaca WebSocket stream.
Provides async connection, authentication, subscription to symbol list,
and broadcasts received messages to an internal asyncio Queue for other
components (e.g., FastAPI WebSocket endpoint) to consume.
"""

import asyncio
import json
from typing import List

import websockets

from src.config import get_settings

class MarketDataService:
    """Connect to Alpaca market data stream and forward messages.

    The service maintains a single background task that runs forever.  It
    writes raw market messages into ``self.queue`` which can be consumed by
    any coroutine (e.g., a FastAPI ``/ws/market`` endpoint).
    """

    def __init__(self, symbols: List[str] | None = None):
        self.settings = get_settings()
        self.symbols = symbols or ["SPY", "QQQ", "IWM"]
        self.uri = "wss://stream.data.alpaca.markets/v2/marketdata"
        self.queue: asyncio.Queue[dict] = asyncio.Queue()
        self._task: asyncio.Task | None = None

    async def _connect(self) -> None:
        async with websockets.connect(self.uri) as ws:
            # Authenticate
            await ws.send(json.dumps({
                "action": "auth",
                "key": self.settings.ALPACA_API_KEY,
                "secret": self.settings.ALPACA_SECRET_KEY,
            }))
            auth_resp = json.loads(await ws.recv())
            if auth_resp.get("status") != "authorized":
                raise RuntimeError("Alpaca market data auth failed")

            # Subscribe to trades for the requested symbols
            await ws.send(json.dumps({
                "action": "subscribe",
                "trades": self.symbols,
            }))

            async for message in ws:
                try:
                    data = json.loads(message)
                except json.JSONDecodeError:
                    continue
                await self.queue.put(data)

    async def start(self) -> None:
        """Start the background task.  Idempotent – calling twice is safe."""
        if self._task is None or self._task.done():
            self._task = asyncio.create_task(self._connect())

    async def stop(self) -> None:
        """Cancel the background task if running."""
        if self._task and not self._task.done():
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass

    async def get_message(self) -> dict:
        """Retrieve the next market message, waiting if necessary."""
        return await self.queue.get()
