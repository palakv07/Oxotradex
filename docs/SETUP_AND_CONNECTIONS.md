# Oxotradex Account Setup & Software Connection Guide

This guide walks you through creating/configuring every account and connecting each software component in the upgraded Oxotradex production stack.

---

## Architecture Stack Overview

| Component | Technology | Location in Repo |
|---|---|---|
| Language & Hot Paths | Python 3.11+ & Rust (`oxotradex_core` PyO3) | `src/`, `rust_core/` |
| Backend API | FastAPI + Uvicorn + WebSockets | `src/api/` |
| Frontend UI | React + TypeScript + Vite + Tailwind CSS | `frontend/` |
| Database | PostgreSQL 16 + TimescaleDB + Alembic | `src/models.py`, `src/db.py`, `alembic/` |
| Cache & Pub/Sub | Redis 7 | `src/services/cache.py` |
| Queue & Task Runner | RabbitMQ (or Kafka) + Celery + Celery Beat | `src/worker/`, `src/services/messaging.py` |
| Containers & Orchestration | Docker Compose & Kubernetes | `docker-compose.yml`, `k8s/` |
| Monitoring & Errors | Prometheus + Grafana + Sentry + JSON Logs | `monitoring/`, `src/observability.py` |
| CI/CD | GitHub Actions | `.github/workflows/` |

---

## Step 1: Configure Your `.env` File

1. Copy the template:
   ```bash
   cp .env.example .env
   ```
2. Generate strong secrets for JWT signing and Fernet API-key encryption:
   ```bash
   python -c "import secrets; print('JWT_SECRET_KEY=' + secrets.token_hex(32))"
   python -c "from cryptography.fernet import Fernet; print('ENCRYPTION_MASTER_KEY=' + Fernet.generate_key().decode())"
   ```
3. Paste both values into `.env`.

---

## Step 2: Connect Your Broker Account (Alpaca Paper Trading)

1. Sign in or create a free account at **https://app.alpaca.markets**.
2. Switch the top-left toggle to **Paper Trading**.
3. Go to **API Keys** → **Generate New Key**.
4. Copy the **API Key ID** (`PK...`) and **Secret Key**.
5. Connect in one of two ways:
   - **Option A (Environment):** Set `ALPACA_API_KEY` and `ALPACA_SECRET_KEY` in `.env` (keep `PAPER=true` and `ALPACA_BASE_URL=https://paper-api.alpaca.markets`).
   - **Option B (Multi-User Encrypted UI):** Register/sign in on the React dashboard (`http://localhost:3000` or `http://localhost:5173`), click **Connections**, and paste your keys. Oxotradex encrypts them with AES/Fernet (`ENCRYPTION_MASTER_KEY`) before storing them in PostgreSQL.

---

## Step 3: Connect Your AI / LLM Account

Choose one provider (or leave `LLM_PROVIDER=mock` for deterministic quantitative selection):

- **Google Gemini:**
  1. Create an API key at **https://aistudio.google.com/apikey**.
  2. Set `LLM_PROVIDER=gemini`, `LLM_MODEL=gemini-2.5-flash`, `GEMINI_API_KEY=...` in `.env` (or in the UI **Connections** modal).
- **OpenAI:**
  1. Create an API key at **https://platform.openai.com/api-keys**.
  2. Set `LLM_PROVIDER=openai`, `LLM_MODEL=gpt-4o`, `OPENAI_API_KEY=...`.
- **Anthropic:**
  1. Create an API key at **https://console.anthropic.com/**.
  2. Set `LLM_PROVIDER=anthropic`, `LLM_MODEL=claude-3-5-sonnet-20241022`, `ANTHROPIC_API_KEY=...`.

---

## Step 4: Connect PostgreSQL + TimescaleDB

### Using Docker (Recommended)
`docker-compose.yml` starts `timescale/timescaledb:latest-pg16` automatically with user/db `oxotradex`:
```bash
docker compose up -d postgres
alembic upgrade head
```

### Connecting Manually / Managed Cloud (Timescale Cloud, Neon, AWS RDS)
1. Create a PostgreSQL 16 database with the `timescaledb` extension enabled.
2. Set `DATABASE_URL` in `.env`:
   ```env
   DATABASE_URL=postgresql+asyncpg://<USER>:<PASSWORD>@<HOST>:5432/<DB_NAME>
   ```
3. Run Alembic migrations to create all tables and the `equity_timeseries` hypertable:
   ```bash
   alembic upgrade head
   ```

---

## Step 5: Connect Redis (Cache & Pub/Sub)

- **Docker:** `docker compose up -d redis`
- **Managed Redis (Upstash / Redis Cloud / ElastiCache):**
  Set in `.env`:
  ```env
  REDIS_URL=redis://:<PASSWORD>@<HOST>:6379/0
  CELERY_RESULT_BACKEND=redis://:<PASSWORD>@<HOST>:6379/2
  ```

---

## Step 6: Connect RabbitMQ (or Kafka) + Celery Workers

### RabbitMQ + Celery
1. Start RabbitMQ via Docker (`docker compose up -d rabbitmq`) or CloudAMQP (**https://www.cloudamqp.com/**).
2. Management UI is available at `http://localhost:15672` (`oxotradex` / `oxotradex_pass`).
3. Set in `.env`:
   ```env
   CELERY_BROKER_URL=amqp://oxotradex:oxotradex_pass@localhost:5672//
   MESSAGE_BROKER_TYPE=rabbitmq
   ```
4. Start the Celery worker & beat scheduler:
   ```bash
   celery -A src.worker.celery_app:celery_app worker --loglevel=info
   celery -A src.worker.celery_app:celery_app beat --loglevel=info
   ```

### Optional Kafka Mode
Set `MESSAGE_BROKER_TYPE=kafka` and `KAFKA_BOOTSTRAP_SERVERS=<broker>:9092` in `.env`.

---

## Step 7: Compile Rust Hot Paths (`oxotradex_core`)

Oxotradex includes a pure-Python fallback, so everything runs even without Rust installed. To enable the native Rust engine:

1. Install Rust via **https://rustup.rs/**.
2. Install `maturin` and build the extension into your Python environment:
   ```bash
   pip install maturin
   cd rust_core
   maturin develop --release
   ```
3. Verify Rust is active via `/health`: `"rust_core": true`.

---

## Step 8: Connect Monitoring (Prometheus, Grafana & Sentry)

### Sentry Error Tracking
1. Create a Python/FastAPI project at **https://sentry.io/**.
2. Copy the DSN and set in `.env`:
   ```env
   SENTRY_DSN=https://<KEY>@o<ORG>.ingest.sentry.io/<PROJECT>
   SENTRY_TRACES_SAMPLE_RATE=0.2
   ```

### Prometheus + Grafana
1. FastAPI exposes metrics automatically at `http://localhost:8000/metrics`.
2. Start Prometheus and Grafana with Docker Compose:
   ```bash
   docker compose up -d prometheus grafana
   ```
3. Open **Prometheus** at `http://localhost:9090` (Target: `backend:8000`).
4. Open **Grafana** at `http://localhost:3001` (`admin` / `oxotradex_admin`). The Prometheus datasource and **Oxotradex Autonomous Options Platform** dashboard are auto-provisioned from `monitoring/grafana/`.

---

## Step 9: Run the Full Stack Locally

### Option A: One-Command Docker Compose (All 9 Services)
```bash
docker compose up --build -d
```
- **React Frontend:** `http://localhost:3000`
- **FastAPI Docs:** `http://localhost:8000/docs`
- **Prometheus:** `http://localhost:9090`
- **Grafana:** `http://localhost:3001`
- **RabbitMQ UI:** `http://localhost:15672`

### Option B: Local Dev Without Docker
Terminal 1 (FastAPI):
```bash
uvicorn src.api.app:app --host 0.0.0.0 --port 8000 --reload
```
Terminal 2 (React Frontend):
```bash
cd frontend && npm install && npm run dev
```
Open `http://localhost:5173`, register your account, and configure your Alpaca/LLM connections in the **Connections** modal.

---

## Step 10: Deploy to Kubernetes & Configure GitHub Actions CI/CD

1. Update secrets in `k8s/config-and-secrets.yaml` and image names in `k8s/workloads.yaml`.
2. Apply manifests:
   ```bash
   kubectl apply -f k8s/namespace.yaml
   kubectl apply -f k8s/config-and-secrets.yaml
   kubectl apply -f k8s/data-services.yaml
   kubectl apply -f k8s/workloads.yaml
   ```
3. GitHub Actions (`.github/workflows/ci.yml` and `deploy.yml`) runs `ruff`, `pytest`, `cargo test`, `npm run build`, and pushes Docker images to `ghcr.io` automatically on push to `main`.
