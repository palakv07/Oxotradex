# Oxotradex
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
   cd frontend && npm install && npm run dev
   ```
   The frontend dev command starts both the FastAPI backend and Vite. The backend
   uses `127.0.0.1:8000`; Vite proxies API and WebSocket requests to that address.

4. **Account & Software Connection Steps:**
   See the complete step-by-step guide in [docs/SETUP_AND_CONNECTIONS.md](docs/SETUP_AND_CONNECTIONS.md).

---

## Running Tests

```bash
pytest -v
cd frontend && npm run build
```
