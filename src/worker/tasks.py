"""Distributed Celery tasks for autonomous options scanning and position lifecycle monitoring."""

from typing import Any, Dict, Optional
from src.config import get_settings
from src.main import AutonomousAgent
from src.services.cache import CacheService
from src.services.messaging import EventBus
from src.worker.celery_app import celery_app


def execute_scan_cycle_sync(dry_run: Optional[bool] = None, user_id: str = "default") -> Dict[str, Any]:
    """Run one autonomous trading cycle synchronously (used by Celery worker or direct API fallback)."""
    settings = get_settings().model_copy()  # never mutate the shared singleton
    if dry_run is not None:
        settings.DRY_RUN = dry_run
    agent = AutonomousAgent(settings=settings, dry_run=settings.DRY_RUN, user_id=user_id)
    completed = agent.run_cycle()

    cache = CacheService(settings)
    bus = EventBus(settings)
    payload = {"user_id": user_id, "completed": completed, "dry_run": settings.DRY_RUN}
    cache.publish("oxotradex:events", {"type": "SCAN_COMPLETED", **payload})
    bus.publish_event("trade.scan.completed", payload)
    return payload


def monitor_positions_sync() -> Dict[str, Any]:
    """Evaluate active open spreads for Take-Profit, Stop-Loss, and DTE expiry."""
    settings = get_settings()
    agent = AutonomousAgent(settings=settings, dry_run=settings.DRY_RUN)
    evaluated = agent.pos_manager.evaluate_open_positions()
    return {"evaluated_count": len(evaluated), "positions": evaluated}


if celery_app is not None:

    @celery_app.task(name="oxotradex.run_scan_cycle", bind=True, max_retries=2)
    def run_scan_cycle_task(self, dry_run: Optional[bool] = None, user_id: str = "default") -> Dict[str, Any]:
        return execute_scan_cycle_sync(dry_run=dry_run, user_id=user_id)

    @celery_app.task(name="oxotradex.monitor_positions")
    def monitor_positions_task() -> Dict[str, Any]:
        return monitor_positions_sync()
else:
    run_scan_cycle_task = None
    monitor_positions_task = None
