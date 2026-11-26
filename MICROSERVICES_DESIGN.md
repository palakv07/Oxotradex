# Microservices Architecture Design for Oxotradex

## 1. Overview
The current monolithic Oxotradex application runs as a single Python process, uses synchronous I/O, a single‑user SQLite database, and cannot scale horizontally.  The proposed redesign splits the system into independent micro‑services, each responsible for a specific bounded context.  Services communicate over HTTP/REST or gRPC and share state through dedicated data stores (PostgreSQL, Redis, TimescaleDB).  An API Gateway provides a single entry point, handling routing, rate‑limiting, authentication, and TLS termination.

## 2. Components & Responsibilities
| Service | Technology | Responsibilities |
|--------|------------|-------------------|
| **API Gateway** | Kong / Traefik (Docker image) | - Expose a unified public API <br> - Route requests to downstream services <br> - Enforce rate‑limits, JWT validation, TLS <br> - Centralized logging & metrics |
| **Auth Service** | FastAPI + PostgreSQL | - User registration, login <br> - JWT issuance & validation <br> - Password hashing, OAuth2 flows <br> - Stores user credentials, roles |
| **Trading Service** | FastAPI + Redis | - Order submission, cancellation <br> - Real‑time position management <br> - Publishes trade events to the Message Bus |
| **Market Data Service** | FastAPI (WebSocket) + TimescaleDB | - Subscribes to external market feeds (e.g., Alpaca, Polygon) <br> - Stores tick / bar data in TimescaleDB <br> - Provides WebSocket streams to clients |
| **Risk Service** | FastAPI + Redis | - Calculates Greeks, correlation, VaR, etc. <br> - Exposes risk‑gate evaluation endpoints <br> - Caches intermediate results in Redis |
| **Notification Service** | Celery worker + Twilio / SendGrid | - Sends email / SMS alerts (order fills, risk breaches) <br> - Background processing of asynchronous jobs |
| **Analytics Service** | FastAPI + Pandas (or a scheduled batch job) | - Generates performance reports, metrics dashboards <br> - Exposes endpoints for historical analysis |

## 3. Data Stores
- **PostgreSQL** – Persistent relational data (users, auth metadata, configuration).
- **Redis** – Low‑latency cache and pub/sub for trade and risk events.
- **TimescaleDB** – Time‑series storage for market data.

## 4. Communication Patterns
1. **Synchronous HTTP/REST** – API Gateway → Service calls (Auth, Trading, Risk, Analytics).
2. **WebSocket** – Market Data Service streams live quotes to UI.
3. **Message Bus (Redis Pub/Sub)** – Trade events emitted by Trading Service, consumed by Risk and Notification services.
4. **Celery (Redis broker)** – Off‑load heavy or delayed tasks to Notification Service.

## 5. Deployment & Scaling
- Each service runs in its own Docker container.  `docker‑compose.yml` provides a local development stack.
- In production, services can be scaled horizontally (e.g., `docker‑service scale trading=3`).  The gateway distributes requests.
- Stateless services (Auth, Trading, Risk) can be replicated behind the gateway.  State is externalised to the databases / Redis.

## 6. Security
- All inbound traffic terminates at the API Gateway which validates JWTs issued by the Auth Service.
- Internal service‑to‑service communication occurs over a private Docker network.
- Secrets (DB passwords, API keys) are injected via Docker secrets or environment variables.

## 7. Development Steps (Implemented in this PR)
1. **Directory layout** – `microservices/` with subfolders for each component.
2. **Skeleton FastAPI apps** – Minimal `main.py` that starts a FastAPI instance and defines a health check endpoint.
3. **Dockerfiles** – Multi‑stage build using `python:3.13-slim`.
4. **docker‑compose.yml** – Orchestrates services plus PostgreSQL, Redis, TimescaleDB.
5. **README & design doc** – This file explains the architecture and integration points.

Future work includes implementing business logic, adding authentication middleware, integrating real market data providers, and writing integration tests.

## 8. Machine Learning Pipeline

- **Regime Classifier** (`src/services/regime_classifier.py`):
  - Scikit‑learn `RandomForestClassifier` trained on user‑provided features.
  - Model persisted to `regime_classifier.pkl` and loaded lazily.
  - Provides a deterministic fallback based on price direction when no model is available.
- **Options Price Predictor** (`src/services/ml_enhancements.py`):
  - LSTM model built with TensorFlow/Keras for option‑price forecasting.
  - Stub methods for training and inference are ready for integration with the data pipeline.
- **Anomaly Detection** (`src/services/anomaly_detection.py`):
  - Simple statistical detector that flags IV spikes exceeding a configurable multiplier of the recent average.
  - Batch‑processing helper for multiple symbols.

These components are deliberately lightweight, have no external network dependencies, and can be invoked from the **Risk Service** or **Analytics Service** via FastAPI endpoints.

## 9. Asynchronous Architecture

The codebase now follows the async pattern introduced in the design document:

```python
async def run_cycle(self):
    account, positions = await asyncio.gather(
        self.broker.get_account_info(),
        self.broker.get_positions(),
    )
```

- All I/O‑bound calls (market data, broker APIs) are async‑compatible.
- The `TradingEngine` (`src/services/trading_engine.py`) provides both an async `run_cycle` and a synchronous wrapper `run_cycle_sync` for legacy callers.
- Celery workers (`src/worker/tasks.py`) continue to use the synchronous path for background jobs.

## 10. Dependency Injection Pattern

A new `src/interfaces.py` file defines `DatabaseInterface` and `BrokerInterface` protocols.  The `TradingEngine` now receives concrete implementations via its constructor, enabling:

- Easy substitution of mock objects in unit tests.
- Future migration to alternative data stores or broker SDKs without touching business logic.
- Clear separation of concerns – the engine no longer imports `src.db` or `src.alpaca_client` directly.

## 11. Configuration Database Schema

A dedicated `UserConfig` table (`src/models/user_config.py`) stores per‑user settings:

- **universe** – JSON array of ticker symbols (default `["SPY","QQQ","IWM"]`).
- **risk_params** – Free‑form JSON blob for risk‑gate thresholds, position sizing factors, etc.

CRUD operations are encapsulated in `src/services/user_config.py` (`UserConfigService`).  The previous hard‑coded `UNIVERSE` constant has been removed; the system now retrieves the universe dynamically via:

```python
service = UserConfigService(Database())
universe = service.get_universe(user_id)
```

This makes the platform multi‑tenant and ready for future UI screens that allow users to customise their tradable universe.

---
*Documentation updated on 2026‑11‑26.*