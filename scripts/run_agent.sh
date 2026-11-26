#!/usr/bin/env bash
set -e

if [ ! -f .env ]; then
    cp .env.example .env
    echo "[IMPORTANT] Created .env from .env.example. Update your Alpaca/LLM/DB credentials."
fi

uvicorn src.api.app:app --host 0.0.0.0 --port 8000 --reload
