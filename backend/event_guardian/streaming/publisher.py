from __future__ import annotations

from typing import Any

import orjson
import structlog
from aiokafka import AIOKafkaProducer

from event_guardian.config import get_settings

logger = structlog.get_logger(__name__)


class RedpandaPublisher:
    def __init__(self) -> None:
        self.enabled = True

    async def publish(self, topic: str, payload: dict[str, Any]) -> str:
        producer: AIOKafkaProducer | None = None
        try:
            producer = AIOKafkaProducer(
                bootstrap_servers=get_settings().redpanda_bootstrap_servers
            )
            await producer.start()
            await producer.send_and_wait(topic, orjson.dumps(payload))
            logger.info("published_redpanda_event", topic=topic)
            return topic
        except Exception as exc:  # pragma: no cover - network-dependent safeguard
            logger.warning("redpanda_publish_failed", topic=topic, error=str(exc))
            return topic
        finally:
            if producer is not None:
                await producer.stop()
