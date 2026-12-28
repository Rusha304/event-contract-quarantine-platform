from __future__ import annotations

from typing import Any

import orjson
import structlog
from aiokafka import AIOKafkaProducer

from event_guardian.config import get_settings

logger = structlog.get_logger(__name__)


class PublishError(RuntimeError):
    """Kafka did not confirm the event."""


class RedpandaPublisher:
    def __init__(self) -> None:
        self.enabled = True

    async def publish(
        self,
        topic: str,
        payload: dict[str, Any],
        *,
        required: bool = False,
        event_id: str | None = None,
    ) -> str:
        """Send one event and wait for Kafka to confirm it.

        With ``required=True`` a failure raises ``PublishError``. Use it whenever
        Kafka holds the only copy of the event. Otherwise a failure is logged.

        ``event_id`` is sent as an ``event-id`` header so that consumers can drop
        a repeat of the same event.
        """
        producer: AIOKafkaProducer | None = None
        headers = [("event-id", event_id.encode())] if event_id else None
        try:
            producer = AIOKafkaProducer(
                bootstrap_servers=get_settings().redpanda_bootstrap_servers,
                acks="all",
                request_timeout_ms=10_000,
            )
            await producer.start()
            await producer.send_and_wait(topic, orjson.dumps(payload), headers=headers)
            logger.info("published_redpanda_event", topic=topic)
            return topic
        except Exception as exc:
            logger.warning("redpanda_publish_failed", topic=topic, error=str(exc))
            if required:
                raise PublishError(f"Kafka did not confirm the event for {topic}.") from exc
            return topic
        finally:
            if producer is not None:
                await producer.stop()
