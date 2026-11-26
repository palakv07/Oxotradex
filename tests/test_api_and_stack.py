"""Integration tests for the upgraded Oxotradex recommended tech stack."""

import pytest
from fastapi.testclient import TestClient

import src.config as cfg_mod
from src.api.app import create_app
from src.api.dependencies import get_db
from src.config import Settings
from src.db import Database
from src.quant_core import (
    black_scholes_greeks,
    calculate_ema,
    calculate_historical_volatility,
    calculate_rsi,
    kelly_position_size,
)
from src.security import APIKeyEncryptor, create_access_token, decode_access_token, hash_password, verify_password
from src.services.backtest import OptionsBacktester


@pytest.fixture()
def isolated_client(monkeypatch, tmp_path):
    db_path = str(tmp_path / "test_oxotradex.db")

    monkeypatch.setenv("DATABASE_URL", f"sqlite+aiosqlite:///{db_path}")
    monkeypatch.setenv("JWT_SECRET_KEY", "test-secret-key-for-oxotradex-pytest")

    cfg_mod._settings = None
    get_db.cache_clear()
    db = Database(db_path=db_path)

    app = create_app()
    app.dependency_overrides[get_db] = lambda: db
    with TestClient(app) as client:
        yield client, db

    app.dependency_overrides.clear()
    get_db.cache_clear()
    cfg_mod._settings = None
    db.engine.dispose()


def test_security_password_jwt_and_fernet():
    pw_hash = hash_password("StrongPassword123!")
    assert verify_password("StrongPassword123!", pw_hash) is True
    assert verify_password("WrongPassword", pw_hash) is False

    settings = Settings(JWT_SECRET_KEY="unit-test-secret", PAPER=True)
    token = create_access_token("usr_123", {"role": "trader"}, settings=settings)
    decoded = decode_access_token(token, settings=settings)
    assert decoded["sub"] == "usr_123"
    assert decoded["role"] == "trader"

    encryptor = APIKeyEncryptor(settings=settings)
    cipher = encryptor.encrypt("PK_ALPACA_TEST_KEY")
    assert cipher != "PK_ALPACA_TEST_KEY"
    assert encryptor.decrypt(cipher) == "PK_ALPACA_TEST_KEY"


def test_quant_core_indicators_and_black_scholes():
    prices = [100.0 + i * 0.5 for i in range(60)]
    ema = calculate_ema(prices, 20)
    rsi = calculate_rsi(prices, 14)
    hv = calculate_historical_volatility(prices, 20)
    assert 100.0 < ema <= prices[-1]
    assert 50.0 <= rsi <= 100.0
    assert hv >= 0.0

    call_price, call_delta, _, _, _ = black_scholes_greeks(100.0, 100.0, 0.25, 0.04, 0.20, is_call=True)
    put_price, put_delta, _, _, _ = black_scholes_greeks(100.0, 100.0, 0.25, 0.04, 0.20, is_call=False)
    assert call_price > 0 and put_price > 0
    assert 0.4 < call_delta < 0.7
    assert -0.6 < put_delta < -0.3

    contracts = kelly_position_size(0.70, 85.0, 170.0, 100000.0, 415.0)
    assert contracts >= 1


def test_fastapi_health_metrics_and_auth_flow(isolated_client):
    client, _ = isolated_client

    health = client.get("/health")
    assert health.status_code == 200
    assert health.json()["status"] == "ok"
    assert health.json()["paper_mode"] is True

    metrics = client.get("/metrics")
    assert metrics.status_code == 200
    assert "oxotradex_" in metrics.text

    # Unauthenticated portfolio access must fail
    assert client.get("/api/v1/portfolio").status_code == 401

    # Register & login
    reg = client.post(
        "/api/v1/auth/register",
        json={"email": "quant@oxotradex.io", "password": "Password123!", "full_name": "Quant"},
    )
    assert reg.status_code == 201
    token = reg.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # Update encrypted Alpaca & LLM connections
    conn_put = client.put(
        "/api/v1/auth/connections",
        headers=headers,
        json={
            "alpaca_api_key": "PK_TEST_123",
            "alpaca_secret_key": "SK_TEST_456",
            "llm_provider": "mock",
            "dry_run": True,
            "universe": ["SPY", "QQQ"],
        },
    )
    assert conn_put.status_code == 200
    assert conn_put.json()["has_alpaca_credentials"] is True

    # Portfolio & risk gates
    portfolio = client.get("/api/v1/portfolio", headers=headers)
    assert portfolio.status_code == 200
    assert portfolio.json()["stack"]["backend"] == "FastAPI"

    gates = client.get("/api/v1/risk-gates", headers=headers)
    assert gates.status_code == 200
    assert len(gates.json()["rules"]) == 8

    # Kill-switch toggle
    ks = client.post("/api/v1/kill-switch", headers=headers, json={"active": True})
    assert ks.status_code == 200
    assert ks.json()["kill_switch_active"] is True
    client.post("/api/v1/kill-switch", headers=headers, json={"active": False})

    # Backtest endpoint
    bt = client.post(
        "/api/v1/backtest",
        headers=headers,
        json={"symbol": "SPY", "lookback_days": 120, "initial_capital": 100000, "contracts": 2},
    )
    assert bt.status_code == 200
    assert bt.json()["symbol"] == "SPY"
    assert bt.json()["trades_count"] > 0

    # Manual scan cycle endpoint
    scan = client.post("/api/v1/scan", headers=headers, json={"dry_run": True, "async_worker": False})
    assert scan.status_code == 200
    assert scan.json()["completed"] is True


def test_backtester_direct():
    bt = OptionsBacktester(Settings(PAPER=True, DRY_RUN=True))
    res = bt.run_backtest(symbol="SPY", lookback_days=120)
    assert res["trades_count"] > 0
    assert "sharpe_ratio" in res
