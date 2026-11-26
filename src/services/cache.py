"""Redis cache and pub/sub service with automatic in-memory fallback for local/test runs."""

import json
import time
from typing import Any, Dict, Optional

from src.config import Settings, get_settings
from src.logger import log_info, log_warning

try:
    import redis
    _HAS_REDIS = True
except ImportError:
    redis = None  # type: ignore[assignment]
    _HAS_REDIS = False


class CacheService:
    """Unified cache abstraction backed by Redis in production and dict+TTL locally."""

    def __init__(self, settings: Optional[Settings] = None):
        self.settings = settings or get_settings()
        self._memory: Dict[str, tuple[float, str]] = {}
        self._client = None

        if _HAS_REDIS and self.settings.REDIS_URL:
            try:
                client = redis.Redis.from_url(
                    self.settings.REDIS_URL,
                    decode_responses=True,
                    socket_connect_timeout=1.0,
                )
                client.ping()
                self._client = client
                log_info("Connected to Redis cache.", event="redis_connected")
            except Exception as e:
                log_warning(f"Redis unavailable ({e}); using in-memory cache fallback.")
                self._client = None

    @property
    def is_redis_connected(self) -> bool:
        return self._client is not None

    def get_json(self, key: str) -> Optional[Any]:
        if self._client is not None:
            try:
                raw = self._client.get(key)
                return json.loads(raw) if raw else None
            except Exception:
                pass
        item = self._memory.get(key)
        if not item:
            return None
        expires_at, raw = item
        if expires_at and time.time() > expires_at:
            self._memory.pop(key, None)
            return None
        return json.loads(raw)

    def set_json(self, key: str, value: Any, ttl_seconds: int = 60) -> None:
        raw = json.dumps(value, default=str)
        if self._client is not None:
            try:
                self._client.setex(key, ttl_seconds, raw)
                return
            except Exception:
                pass
        expires_at = time.time() + ttl_seconds if ttl_seconds > 0 else 0.0
        self._memory[key] = (expires_at, raw)

    def publish(self, channel: str, payload: Dict[str, Any]) -> None:
        raw = json.dumps(payload, default=str)
        if self._client is not None:
            try:
                self._client.publish(channel, raw)
                return
            except Exception:
                pass
        self._memory[f"pubsub:{channel}"] = (0.0, raw)
