"""Configuration and Environment Settings for Oxotradex: Recommended Production Tech Stack."""

import json
from typing import List, Optional
from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings with environment variable loading and validation."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # --------------------------------------------------------------------------
    # Environment & API Server
    # --------------------------------------------------------------------------
    APP_ENV: str = Field(default="development", description="Application environment")
    LOG_FORMAT: str = Field(default="json", description="Logging format: 'json' or 'console'")
    API_HOST: str = Field(default="0.0.0.0", description="FastAPI bind host")
    API_PORT: int = Field(default=8000, description="FastAPI bind port")
    CORS_ORIGINS: List[str] = Field(
        default=["http://localhost:5173", "http://localhost:3000"],
        description="Allowed CORS origins for React frontend",
    )

    # --------------------------------------------------------------------------
    # Security, JWT & Encryption
    # --------------------------------------------------------------------------
    JWT_SECRET_KEY: str = Field(
        default="oxotradex-dev-secret-change-in-production",
        description="JWT HS256 signing secret",
    )
    JWT_ALGORITHM: str = Field(default="HS256", description="JWT signing algorithm")
    ACCESS_TOKEN_EXPIRE_MINUTES: int = Field(default=1440, description="JWT expiry in minutes")
    ENCRYPTION_MASTER_KEY: Optional[str] = Field(
        default=None,
        description="Base64 Fernet master key for encrypting per-user brokerage & LLM secrets",
    )

    # --------------------------------------------------------------------------
    ALLOW_REGISTRATION: bool = Field(default=True, description="Allow new sign-ups")
    REQUIRE_DATABASE: bool = Field(default=False, description="Fail instead of falling back to SQLite")

    # Database (PostgreSQL + TimescaleDB, with SQLite local fallback)
    # --------------------------------------------------------------------------
    DATABASE_URL: str = Field(
        default="sqlite+aiosqlite:///./alpaca_agent.db",
        description="SQLAlchemy async URL (postgresql+asyncpg://... or sqlite+aiosqlite:///...)",
    )
    DB_PATH: str = Field(default="alpaca_agent.db", description="Legacy SQLite fallback path")

    # --------------------------------------------------------------------------
    # Cache, Queue & Celery Task Runner
    # --------------------------------------------------------------------------
    REDIS_URL: str = Field(default="redis://localhost:6379/0", description="Redis cache/pubsub URL")
    CELERY_BROKER_URL: str = Field(
        default="amqp://oxotradex:oxotradex_pass@localhost:5672//",
        description="Celery broker URL (RabbitMQ AMQP or Redis)",
    )
    CELERY_RESULT_BACKEND: str = Field(
        default="redis://localhost:6379/2",
        description="Celery result backend URL",
    )
    MESSAGE_BROKER_TYPE: str = Field(
        default="rabbitmq",
        description="Event streaming broker: 'rabbitmq', 'kafka', or 'memory'",
    )
    KAFKA_BOOTSTRAP_SERVERS: str = Field(
        default="localhost:9092",
        description="Kafka bootstrap servers if MESSAGE_BROKER_TYPE=kafka",
    )

    # --------------------------------------------------------------------------
    # Monitoring & Observability (Prometheus + Sentry)
    # --------------------------------------------------------------------------
    METRICS_ENABLED: bool = Field(default=True, description="Expose Prometheus /metrics endpoint")
    SENTRY_DSN: Optional[str] = Field(default=None, description="Sentry error tracking DSN")
    SENTRY_TRACES_SAMPLE_RATE: float = Field(default=0.2, description="Sentry tracing sample rate")

    # --------------------------------------------------------------------------
    # Phase 1 SaaS Integrations: Stripe, Twilio, SendGrid, Paper Simulator
    # --------------------------------------------------------------------------
    STRIPE_SECRET_KEY: Optional[str] = Field(default=None, description="Stripe secret API key")
    STRIPE_WEBHOOK_SECRET: Optional[str] = Field(default=None, description="Stripe webhook signing secret")
    STRIPE_SUCCESS_URL: str = Field(default="http://localhost:5173/?billing=success", description="Stripe checkout success URL")
    STRIPE_CANCEL_URL: str = Field(default="http://localhost:5173/?billing=cancel", description="Stripe checkout cancel URL")

    TWILIO_ACCOUNT_SID: Optional[str] = Field(default=None, description="Twilio Account SID for SMS alerts")
    TWILIO_AUTH_TOKEN: Optional[str] = Field(default=None, description="Twilio Auth Token")
    TWILIO_FROM_NUMBER: Optional[str] = Field(default=None, description="Twilio sender phone number")

    SENDGRID_API_KEY: Optional[str] = Field(default=None, description="SendGrid API Key for email alerts")
    SENDGRID_FROM_EMAIL: str = Field(default="alerts@oxotradex.io", description="Sender email for trade alerts")
    FCM_SERVER_KEY: Optional[str] = Field(default=None, description="Firebase Cloud Messaging server key")

    PAPER_SLIPPAGE_PCT: float = Field(default=0.001, description="Simulated slippage fraction (0.1%)")
    PAPER_COMMISSION_PER_CONTRACT: float = Field(default=0.65, description="Simulated commission per contract ($0.65)")
    ALPACA_STREAM_URL: str = Field(default="wss://stream.data.alpaca.markets/v2/iex", description="Alpaca market data WebSocket URI")

    # --------------------------------------------------------------------------
    # Alpaca Trading API Credentials
    # --------------------------------------------------------------------------
    ALPACA_API_KEY: str = Field(default="", description="Alpaca Paper API Key")
    ALPACA_SECRET_KEY: str = Field(default="", description="Alpaca Paper Secret Key")
    ALPACA_BASE_URL: str = Field(default="https://paper-api.alpaca.markets", description="Alpaca Trading Base URL")
    ALPACA_DATA_URL: str = Field(default="https://data.alpaca.markets", description="Alpaca Market Data URL")

    # Safety: Enforce paper trading for this agent
    PAPER: bool = Field(default=True, description="Enforce paper trading environment")
    DRY_RUN: bool = Field(default=False, description="Simulate orders without broker execution")

    # --------------------------------------------------------------------------
    # LLM Settings
    # --------------------------------------------------------------------------
    LLM_PROVIDER: str = Field(default="mock", description="LLM provider: 'gemini', 'openai', 'anthropic', or 'mock'")
    GEMINI_API_KEY: Optional[str] = Field(default=None, description="Google Gemini API Key")
    OPENAI_API_KEY: Optional[str] = Field(default=None, description="OpenAI API Key")
    ANTHROPIC_API_KEY: Optional[str] = Field(default=None, description="Anthropic API Key")
    LLM_MODEL: str = Field(default="gemini-2.5-flash", description="Specific LLM model identifier")

    # --------------------------------------------------------------------------
    # Hard Risk Gates & Strategy Parameters
    # --------------------------------------------------------------------------
    TARGET_STARTING_EQUITY: float = Field(default=100000.0, description="Baseline starting paper equity")
    MAX_EQUITY_RISK_PER_TRADE_PCT: float = Field(default=0.03, description="Max 3% risk of equity per trade")
    MAX_CONCURRENT_POSITIONS: int = Field(default=5, description="Max concurrent open spread positions")
    DAILY_LOSS_CIRCUIT_BREAKER_PCT: float = Field(default=0.025, description="Daily loss limit (-2.5% halts trading)")
    TAKE_PROFIT_PCT: float = Field(default=0.50, description="Take profit at 50% max credit received")
    STOP_LOSS_MULTIPLE: float = Field(default=2.0, description="Stop loss at 2.0x credit received")
    MIN_DTE: int = Field(default=7, description="Minimum days to expiration for candidates")
    MAX_DTE: int = Field(default=45, description="Maximum days to expiration for candidates")
    MAX_SHORT_DELTA: float = Field(default=0.30, description="Maximum short leg delta threshold")
    MIN_CREDIT: float = Field(default=0.20, description="Minimum credit in dollars per share ($20/contract)")
    MIN_OPEN_INTEREST: int = Field(default=50, description="Minimum open interest for liquidity")
    MAX_BID_ASK_SPREAD: float = Field(default=0.25, description="Max acceptable bid-ask spread in dollars")

    # --------------------------------------------------------------------------
    # Autonomous Loop & Universe
    # --------------------------------------------------------------------------
    SCAN_INTERVAL_MINUTES: int = Field(default=15, description="Scan interval in minutes")
    UNIVERSE: List[str] = Field(
        default=["SPY", "QQQ", "IWM", "AAPL", "MSFT", "NVDA"],
        description="Universe of underlying symbols",
    )

    @field_validator("UNIVERSE", "CORS_ORIGINS", mode="before")
    @classmethod
    def parse_list_field(cls, v):
        if isinstance(v, str):
            try:
                parsed = json.loads(v)
                if isinstance(parsed, list):
                    return parsed
            except Exception:
                return [s.strip() for s in v.split(",") if s.strip()]
        return v

    @field_validator("PAPER")
    @classmethod
    def enforce_paper_trading(cls, v):
        if not v:
            raise ValueError("Live trading is strictly prohibited in this configuration. PAPER must be True.")
        return True


# Global settings singleton
_settings: Optional[Settings] = None


def get_settings() -> Settings:
    """Retrieve or initialize the application settings singleton."""
    global _settings
    if _settings is None:
        _settings = Settings()
    return _settings
