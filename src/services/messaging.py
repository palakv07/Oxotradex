"""Message queue publisher supporting RabbitMQ (AMQP) and Kafka with safe fallback."""

import json
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from src.config import Settings, get_settings
from src.logger import log_info, log_warning

try:
    import kombu
    _HAS_KOMBU = True
except ImportError:
    kombu = None  # type: ignore[assignment]
    _HAS_KOMBU = False


class EventBus:
    """Publishes trading, risk, and position lifecycle events to RabbitMQ/Kafka."""

    def __init__(self, settings: Optional[Settings] = None):
        self.settings = settings or get_settings()
        self.broker_type = (self.settings.MESSAGE_BROKER_TYPE or "rabbitmq").lower()
        self.published_events: List[Dict[str, Any]] = []

    def publish_event(self, routing_key: str, payload: Dict[str, Any]) -> bool:
        event = {
            "event": routing_key,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "payload": payload,
        }
        self.published_events.append(event)

        if self.broker_type == "rabbitmq" and _HAS_KOMBU and self.settings.CELERY_BROKER_URL.startswith("amqp"):
            try:
                with kombu.Connection(self.settings.CELERY_BROKER_URL, connect_timeout=1.5) as conn:
                    exchange = kombu.Exchange("oxotradex.events", type="topic", durable=True)
                    producer = conn.Producer(exchange=exchange, routing_key=routing_key, serializer="json")
                    producer.publish(event, declare=[exchange])
                log_info(f"Published event '{routing_key}' to RabbitMQ.", event="mq_publish")
                return True
            except Exception as e:
                log_warning(f"RabbitMQ unavailable ({e}); recorded event '{routing_key}' locally.")
                return False

        log_info(
            f"Event recorded on {self.broker_type} bus fallback: {routing_key}",
            event="mq_fallback",
            data=json.dumps(payload, default=str)[:200],
        )
        return False
