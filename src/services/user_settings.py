"""Per-user settings, so one tenant never uses another's (or the operator's) keys."""
from src.security import APIKeyEncryptor

def settings_for_user(base, db, user_id):
    s = base.model_copy()
    if user_id == "default":  # CLI / single-operator mode
        return s
    c = db.get_user_config(user_id)
    enc = APIKeyEncryptor(settings=base)
    dec = lambda k: enc.decrypt(c[k]) if c.get(k) else ""
    s.ALPACA_API_KEY = dec("encrypted_alpaca_key")
    s.ALPACA_SECRET_KEY = dec("encrypted_alpaca_secret")
    s.GEMINI_API_KEY = s.OPENAI_API_KEY = s.ANTHROPIC_API_KEY = None
    s.LLM_PROVIDER, key = c["llm_provider"], dec("encrypted_llm_api_key")
    if s.LLM_PROVIDER != "mock" and key:
        setattr(s, f"{s.LLM_PROVIDER.upper()}_API_KEY", key)
        s.LLM_MODEL = c["llm_model"]
    else:
        s.LLM_PROVIDER = "mock"
    s.MAX_EQUITY_RISK_PER_TRADE_PCT = c["max_risk_per_trade_pct"]
    s.MAX_CONCURRENT_POSITIONS = c["max_concurrent_positions"]
    s.DAILY_LOSS_CIRCUIT_BREAKER_PCT = c["daily_loss_limit_pct"]
    s.UNIVERSE = c["universe"]
    return s
