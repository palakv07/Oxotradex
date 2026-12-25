"""Authentication and encrypted brokerage/LLM connection configuration endpoints."""

from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field

from src.api.dependencies import get_current_user, get_db
from src.config import Settings, get_settings
from src.db import Database
from src.security import (
    APIKeyEncryptor,
    create_access_token,
    hash_password,
    verify_password,
)

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])


class RegisterRequest(BaseModel):
    email: str = Field(pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(default="Trader", min_length=1, max_length=120)


class LoginRequest(BaseModel):
    email: str = Field(pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    password: str


class ConnectionSettingsUpdate(BaseModel):
    alpaca_api_key: Optional[str] = None
    alpaca_secret_key: Optional[str] = None
    llm_provider: Optional[str] = Field(default=None, pattern="^(mock|gemini|openai|anthropic)$")
    llm_model: Optional[str] = None
    llm_api_key: Optional[str] = None
    dry_run: Optional[bool] = None
    max_risk_per_trade_pct: Optional[float] = Field(default=None, gt=0.0, le=0.10)
    max_concurrent_positions: Optional[int] = Field(default=None, ge=1, le=25)
    daily_loss_limit_pct: Optional[float] = Field(default=None, gt=0.0, le=0.10)
    universe: Optional[List[str]] = None


@router.post("/register", status_code=status.HTTP_201_CREATED)
def register(
    body: RegisterRequest,
    db: Database = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> Dict[str, Any]:
    if not settings.ALLOW_REGISTRATION:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Registration is closed")
    if db.get_user_by_email(body.email):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already registered")
    user = db.create_user(
        email=body.email,
        hashed_password=hash_password(body.password),
        full_name=body.full_name,
    )
    token = create_access_token(user["id"], {"email": user["email"], "role": user["role"]}, settings=settings)
    return {"access_token": token, "token_type": "bearer", "user": user}


@router.post("/login")
def login(
    body: LoginRequest,
    db: Database = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> Dict[str, Any]:
    user = db.get_user_by_email(body.email)
    if not user or not verify_password(body.password, user["hashed_password"]):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")
    token = create_access_token(user["id"], {"email": user["email"], "role": user["role"]}, settings=settings)
    safe_user = {k: v for k, v in user.items() if k != "hashed_password"}
    return {"access_token": token, "token_type": "bearer", "user": safe_user}


@router.get("/me")
def me(current_user: Dict[str, Any] = Depends(get_current_user)) -> Dict[str, Any]:
    return current_user


@router.get("/connections")
def get_connections(
    current_user: Dict[str, Any] = Depends(get_current_user),
    db: Database = Depends(get_db),
) -> Dict[str, Any]:
    cfg = db.get_user_config(current_user["id"])
    return {
        "user_id": cfg["user_id"],
        "has_alpaca_credentials": bool(cfg.get("encrypted_alpaca_key") and cfg.get("encrypted_alpaca_secret")),
        "has_llm_api_key": bool(cfg.get("encrypted_llm_api_key")),
        "llm_provider": cfg["llm_provider"],
        "llm_model": cfg["llm_model"],
        "dry_run": cfg["dry_run"],
        "max_risk_per_trade_pct": cfg["max_risk_per_trade_pct"],
        "max_concurrent_positions": cfg["max_concurrent_positions"],
        "daily_loss_limit_pct": cfg["daily_loss_limit_pct"],
        "universe": cfg["universe"],
    }


@router.put("/connections")
def update_connections(
    body: ConnectionSettingsUpdate,
    current_user: Dict[str, Any] = Depends(get_current_user),
    db: Database = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> Dict[str, Any]:
    encryptor = APIKeyEncryptor(settings=settings)
    updates: Dict[str, Any] = {
        "llm_provider": body.llm_provider,
        "llm_model": body.llm_model,
        "dry_run": body.dry_run,
        "max_risk_per_trade_pct": body.max_risk_per_trade_pct,
        "max_concurrent_positions": body.max_concurrent_positions,
        "daily_loss_limit_pct": body.daily_loss_limit_pct,
        "universe": [s.strip().upper() for s in body.universe] if body.universe else None,
    }
    if body.alpaca_api_key:
        updates["encrypted_alpaca_key"] = encryptor.encrypt(body.alpaca_api_key.strip())
    if body.alpaca_secret_key:
        updates["encrypted_alpaca_secret"] = encryptor.encrypt(body.alpaca_secret_key.strip())
    if body.llm_api_key:
        updates["encrypted_llm_api_key"] = encryptor.encrypt(body.llm_api_key.strip())

    cfg = db.update_user_config(current_user["id"], updates)
    return {
        "status": "updated",
        "has_alpaca_credentials": bool(cfg.get("encrypted_alpaca_key") and cfg.get("encrypted_alpaca_secret")),
        "has_llm_api_key": bool(cfg.get("encrypted_llm_api_key")),
        "llm_provider": cfg["llm_provider"],
        "llm_model": cfg["llm_model"],
        "dry_run": cfg["dry_run"],
        "universe": cfg["universe"],
    }
