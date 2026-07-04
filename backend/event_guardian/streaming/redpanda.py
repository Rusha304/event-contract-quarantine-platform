from __future__ import annotations

from aiokafka import AIOKafkaProducer

from event_guardian.config import get_settings


async def build_producer() -> AIOKafkaProducer:
    settings = get_settings()
    producer = AIOKafkaProducer(bootstrap_servers=settings.redpanda_bootstrap_servers)
    await producer.start()
    return producer
