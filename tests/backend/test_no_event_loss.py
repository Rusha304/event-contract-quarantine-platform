"""Events must survive Kafka outages, crashes, and repeated requests."""

from __future__ import annotations

from pathlib import Path

import fakeredis.aioredis
import pytest
from event_guardian.cli import seed_data
from event_guardian.contracts.schema_loader import load_schema_file
from event_guardian.quarantine.replay import ReplayService
from event_guardian.quarantine.service import EventProcessingService
from event_guardian.quarantine.status import REPLAYED
from event_guardian.redis_client import set_redis_client
from event_guardian.storage.models import AuditLog, ReplayJob
from event_guardian.storage.repository import Repository
from event_guardian.streaming.publisher import PublishError
from sqlalchemy import func, select

TOPIC = "events.valid.inventory_reserved"
VALID = load_schema_file(Path("examples/events/valid/inventory_reserved_valid.json"))
INVALID = load_schema_file(Path("examples/events/invalid/inventory_reserved_missing_sku.json"))


@pytest.fixture(autouse=True)
async def _inject_fakeredis():
    fake = fakeredis.aioredis.FakeRedis(decode_responses=True)
    set_redis_client(fake)
    yield
    await fake.aclose()
    set_redis_client(None)  # type: ignore[arg-type]


def envelope(payload):
    return {
        "producer": "inventory-service",
        "event_type": "inventory_reserved",
        "event_version": "1.0",
        "payload": payload,
    }


@pytest.fixture
async def quarantine_id(session):
    await seed_data()
    result = await EventProcessingService(session).ingest_event(envelope(INVALID))
    return result["quarantine_id"]


async def count(session, model):
    return await session.scalar(select(func.count()).select_from(model))


async def test_replay_is_not_marked_done_when_kafka_is_down(session, quarantine_id, kafka):
    kafka.down = True
    with pytest.raises(PublishError):
        await ReplayService(session).replay(quarantine_id, VALID)

    item = await Repository(session).get_quarantined_event(quarantine_id)
    assert item.status != REPLAYED
    assert item.replayed_at is None
    assert await count(session, ReplayJob) == 0

    kafka.down = False
    result = await ReplayService(session).replay(quarantine_id, VALID)
    assert result["status"] == REPLAYED
    assert result["idempotent"] is False
    assert len(kafka.topic(TOPIC)) == 1


async def test_crash_before_commit_can_be_retried(session, quarantine_id, kafka, monkeypatch):
    async def crash(*_args, **_kwargs):
        raise RuntimeError("process killed")

    with monkeypatch.context() as patch:
        patch.setattr(Repository, "complete_replay", crash)
        with pytest.raises(RuntimeError):
            await ReplayService(session).replay(quarantine_id, VALID)
    await session.rollback()

    result = await ReplayService(session).replay(quarantine_id, VALID)
    assert result["idempotent"] is False

    first, second = kafka.topic(TOPIC)
    assert first[2] == second[2] == [("event-id", result["idempotency_key"].encode())]


async def test_second_replay_sends_nothing(session, quarantine_id, kafka):
    await ReplayService(session).replay(quarantine_id, VALID)
    await ReplayService(session).replay(quarantine_id, VALID)
    assert len(kafka.topic(TOPIC)) == 1
    assert await count(session, ReplayJob) == 1
    assert await count(session, AuditLog) == 1


async def test_replay_api_returns_503_when_kafka_is_down(client, session, quarantine_id, kafka):
    kafka.down = True
    response = await client.post(f"/api/quarantine/{quarantine_id}/replay", json={"payload": VALID})
    assert response.status_code == 503


async def test_ingest_reports_a_valid_event_kafka_did_not_take(client, session, kafka):
    await seed_data()
    kafka.down = True
    assert (await client.post("/api/events", json=envelope(VALID))).status_code == 503


async def test_invalid_event_is_kept_when_kafka_is_down(client, session, kafka):
    await seed_data()
    kafka.down = True
    response = await client.post("/api/events", json=envelope(INVALID))
    assert response.status_code == 200
    assert response.json()["quarantine_id"]
