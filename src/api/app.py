"""FastAPI application entrypoint with CORS, Prometheus /metrics, Sentry, and WebSocket stream."""

import asyncio
import time
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Set

from fastapi import FastAPI, Response, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from src.api.dependencies import get_db
from src.api.routes.auth import router as auth_router
from src.api.routes.trading import router as trading_router
from src.config import get_settings
from src.logger import log_info
from src.observability import (
    HTTP_REQUEST_DURATION,
    HTTP_REQUESTS_TOTAL,
    init_sentry,
    render_prometheus_metrics,
)
from src.quant_core import RUST_BACKEND_ACTIVE


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    init_sentry(settings)
    get_db()
    log_info("Oxotradex FastAPI backend started.", event="startup", rust_core=RUST_BACKEND_ACTIVE)
    yield
    log_info("Oxotradex FastAPI backend shutting down.", event="shutdown")


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="Oxotradex API",
        version="0.2.0",
        description="Autonomous Options Alpha Platform (FastAPI + PostgreSQL/TimescaleDB + Redis + Celery + Rust)",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.middleware("http")
    async def prometheus_middleware(request, call_next):
        start = time.perf_counter()
        response = await call_next(request)
        elapsed = time.perf_counter() - start
        path = request.url.path
        HTTP_REQUESTS_TOTAL.labels(method=request.method, path=path, status=str(response.status_code)).inc()
        HTTP_REQUEST_DURATION.labels(method=request.method, path=path).observe(elapsed)
        return response

    app.include_router(auth_router)
    app.include_router(trading_router)

    @app.get("/health", tags=["system"])
    def health():
        return {
            "status": "ok",
            "service": "oxotradex-api",
            "version": "0.2.0",
            "rust_core": RUST_BACKEND_ACTIVE,
            "paper_mode": settings.PAPER,
        }

    @app.get("/metrics", tags=["monitoring"])
    def metrics():
        if not settings.METRICS_ENABLED:
            return Response(status_code=404)
        payload, content_type = render_prometheus_metrics()
        return Response(content=payload, media_type=content_type)

    active_connections: Set[WebSocket] = set()

    @app.websocket("/ws/stream")
    async def ws_stream(websocket: WebSocket):
        await websocket.accept()
        active_connections.add(websocket)
        try:
            while True:
                # Unauthenticated socket: send only a refresh tick, never account data.
                await websocket.send_json({"type": "PORTFOLIO_HEARTBEAT"})
                await asyncio.sleep(5)
        except WebSocketDisconnect:
            active_connections.discard(websocket)
        except Exception:
            active_connections.discard(websocket)

    static = Path(__file__).resolve().parents[2] / "static"
    if static.is_dir():  # built React app (production image)
        app.mount("/", StaticFiles(directory=static, html=True), name="ui")

    return app


app = create_app()
