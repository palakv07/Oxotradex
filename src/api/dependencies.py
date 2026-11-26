"""FastAPI dependency injection helpers for database, cache, and JWT auth."""

from functools import lru_cache
from typing import Any, Dict, Optional

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from src.config import Settings, get_settings
from src.db import Database
from src.security import decode_access_token
from src.services.cache import CacheService
from src.services.messaging import EventBus

bearer_scheme = HTTPBearer(auto_error=False)


@lru_cache(maxsize=1)
def get_db() -> Database:
    settings = get_settings()
    return Database(database_url=settings.DATABASE_URL)


@lru_cache(maxsize=1)
def get_cache() -> CacheService:
    return CacheService(get_settings())


@lru_cache(maxsize=1)
def get_event_bus() -> EventBus:
    return EventBus(get_settings())


def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    db: Database = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> Dict[str, Any]:
    """Authenticate Bearer JWT and return the active user record."""
    if credentials is None or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing authentication token",
            headers={"WWW-Authenticate": "Bearer"},
        )
    try:
        payload = decode_access_token(credentials.credentials, settings=settings)
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(e),
            headers={"WWW-Authenticate": "Bearer"},
        )

    user = db.get_user_by_id(payload["sub"])
    if not user or not user.get("is_active", True):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User inactive or not found")
    return user
