@echo off
if not exist .env (
    copy .env.example .env
    echo [IMPORTANT] Created .env from .env.example. Update your Alpaca/LLM/DB credentials.
)

uvicorn src.api.app:app --host 0.0.0.0 --port 8000 --reload
