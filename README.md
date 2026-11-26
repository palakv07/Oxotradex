# Oxotradex: Autonomous Options Alpha Platform

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Python: 3.11+](https://img.shields.io/badge/Python-3.11%2B-blue.svg)](https://www.python.org/)
[![Rust: Hot Paths](https://img.shields.io/badge/Rust-PyO3%20Hot%20Paths-orange.svg)](rust_core/)
[![FastAPI](https://img.shields.io/badge/Backend-FastAPI-009688.svg)](src/api/app.py)
[![React + TypeScript](https://img.shields.io/badge/Frontend-React%20%2B%20TS-61dafb.svg)](frontend/)
[![PostgreSQL + TimescaleDB](https://img.shields.io/badge/DB-PostgreSQL%20%2B%20TimescaleDB-336791.svg)](alembic/)

> **Oxotradex** is a production-hardened autonomous options trading platform that harvests volatility risk premium ($\Theta$ decay) using defined-risk credit spreads and Iron Condors, governed by an AI decision engine and **8 inviolable deterministic risk gates**.

---

## Production Technology Stack

| Component | Technology | Purpose |
|---|---|---|
| **Core & Hot Paths** | Python 3.11+ + Rust (`oxotradex_core`) | Regime indicators, Black-Scholes Greeks, Kelly sizing |
| **Web & Real-Time API** | FastAPI + WebSockets + JWT + Fernet | Multi-user REST API, live portfolio stream, encrypted keys |
| **Frontend UI** | React + TypeScript + Vite + Tailwind CSS | Responsive trading terminal, backtester, audit trail |
| **Database** | PostgreSQL 16 + TimescaleDB + Alembic | Relational state + `equity_timeseries` hypertable |
| **Cache** | Redis 7 | Portfolio caching & pub/sub event distribution |
| **Queue & Workers** | RabbitMQ / Kafka + Celery + Celery Beat | Distributed scan cycles & 1-minute position monitoring |
| **Containers** | Docker Compose + Kubernetes (`k8s/`) | Reproducible local & cluster deployments |
| **Monitoring** | Prometheus + Grafana + Sentry + JSON logs | Metrics (`/metrics`), dashboards, error tracking |
| **CI/CD** | GitHub Actions (`.github/workflows/`) | Automated lint, pytest, Rust check, React build, Docker publish |

---

## Quick Start

1. **Configure environment:**
   ```bash
   cp .env.example .env
   ```
2. **Start the full stack with Docker Compose:**
   ```bash
   docker compose up --build -d
   ```
   - React Dashboard: `http://localhost:3000`
   - FastAPI Swagger Docs: `http://localhost:8000/docs`
   - Prometheus: `http://localhost:9090` | Grafana: `http://localhost:3001`

3. **Or run locally without Docker:**
   ```bash
   pip install -r requirements.txt
   uvicorn src.api.app:app --reload --port 8000
   ```
   ```bash
   cd frontend && npm install && npm run dev
   ```

4. **Account & Software Connection Steps:**
   See the complete step-by-step guide in [docs/SETUP_AND_CONNECTIONS.md](docs/SETUP_AND_CONNECTIONS.md).

---

## Running Tests

```bash
pytest -v
cd frontend && npm run build
```
