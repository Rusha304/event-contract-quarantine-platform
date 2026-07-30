from __future__ import annotations

from pathlib import Path

import fakeredis.aioredis
import pytest
from event_guardian.aws.sqs_quarantine import SQSService
from event_guardian.cli import seed_data
from event_guardian.contracts.schema_loader import load_schema_file
from event_guardian.quarantine.replay import ReplayService
from event_guardian.quarantine.service import EventProcessingService
from event_guardian.redis_client import set_redis_client


@pytest.fixture(autouse=True)
async def _inject_fakeredis():
    fake = fakeredis.aioredis.FakeRedis(decode_responses=True)
    set_redis_client(fake)
    yield
    await fake.aclose()
    set_redis_client(None)  # type: ignore[arg-type]


@pytest.mark.asyncio
async def test_invalid_event_creates_quarantine_and_sqs_message(session):
    await seed_data()
    payload = load_schema_file(Path("examples/events/invalid/order_created_amount_string.json"))
    result = await EventProcessingService(session).ingest_event({"producer": "order-service", "event_type": payload["event_type"], "event_version": payload["event_version"], "payload": payload})
    assert result["valid"] is False
    assert result["quarantine_id"] is not None
    assert result["sqs_message_id"] is not None
    assert SQSService().inspect_messages()


@pytest.mark.asyncio
async def test_revalidation_and_replay_rules(session):
    await seed_data()
    invalid_payload = load_schema_file(Path("examples/events/invalid/inventory_reserved_missing_sku.json"))
    valid_payload = load_schema_file(Path("examples/events/valid/inventory_reserved_valid.json"))
    process = EventProcessingService(session)
    result = await process.ingest_event({"producer": "inventory-service", "event_type": invalid_payload["event_type"], "event_version": invalid_payload["event_version"], "payload": invalid_payload})
    replay_service = ReplayService(session)

    validation = await replay_service.revalidate(result["quarantine_id"], invalid_payload)
    assert validation["valid"] is False

    replay_validation = await replay_service.revalidate(result["quarantine_id"], valid_payload)
    assert replay_validation["valid"] is True

    replay_result = await replay_service.replay(result["quarantine_id"], valid_payload)
    assert replay_result["status"] == "replayed"
