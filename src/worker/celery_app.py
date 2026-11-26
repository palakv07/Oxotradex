"""Celery application configuration with RabbitMQ/Redis broker and periodic beat schedule."""

from datetime import timedelta
from src.config import get_settings

settings = get_settings()

try:
    from celery import Celery

    celery_app = Celery(
        "oxotradex",
        broker=settings.CELERY_BROKER_URL,
        backend=settings.CELERY_RESULT_BACKEND,
        include=["src.worker.tasks"],
    )
    celery_app.conf.update(
        task_serializer="json",
        accept_content=["json"],
        result_serializer="json",
        timezone="UTC",
        enable_utc=True,
        task_acks_late=True,
        worker_prefetch_multiplier=1,
        beat_schedule={
            "autonomous-options-scan": {
                "task": "oxotradex.run_scan_cycle",
                "schedule": timedelta(minutes=settings.SCAN_INTERVAL_MINUTES),
            },
            "monitor-open-positions": {
                "task": "oxotradex.monitor_positions",
                "schedule": timedelta(minutes=1),
            },
        },
    )
except ImportError:
    celery_app = None
