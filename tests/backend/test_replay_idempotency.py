from __future__ import annotations

from pathlib import Path

import fakeredis.aioredis
import pytest
from event_guardian.cli import seed_data
from event_guardian.contracts.registry import ContractRegistryService
from event_guardian.contracts.schema_loader import load_schema_file
from event_guardian.quarantine.replay import ReplayService
from event_guardian.quarantine.service import EventProcessingService
from event_guardian.redis_client import set_redis_client
from event_guardian.storage.repository import Repository


@pytest.fixture(autouse=True)
async def _inject_fakeredis():
    fake = fakeredis.aioredis.FakeRedis(decode_responses=True)
    set_redis_client(fake)
    yield
    await fake.aclose()
    set_redis_client(None)  # type: ignore[arg-type]


async def _quarantine_inventory_event(session):
    """Seed data, ingest an invalid inventory event, return its quarantine_id."""
    await seed_data()
    invalid_payload = load_schema_file(
        Path("examples/events/invalid/inventory_reserved_missing_sku.json")
    )
    result = await EventProcessingService(session).ingest_event(
        {
            "producer": "inventory-service",
            "event_type": invalid_payload["event_type"],
            "event_version": invalid_payload["event_version"],
            "payload": invalid_payload,
        }
    )
    return result["quarantine_id"]


@pytest.mark.asyncio
async def test_duplicate_replay_delivery_is_suppressed(session):
    quarantine_id = await _quarantine_inventory_event(session)

    valid_payload = load_schema_file(
        Path("examples/events/valid/inventory_reserved_valid.json")
    )
    replay_svc = ReplayService(session)

    first = await replay_svc.replay(quarantine_id, valid_payload)
    assert first["status"] == "replayed"
    assert first["idempotent"] is False
    assert "idempotency_key" in first

    second = await replay_svc.replay(quarantine_id, valid_payload)
    assert second["status"] == "replayed"
    assert second["idempotent"] is True
    assert second["replay_job_id"] == first["replay_job_id"]
    assert second["idempotency_key"] == first["idempotency_key"]


@pytest.mark.asyncio
async def test_duplicate_replay_db_fallback_when_redis_empty(session):
    """Even without a Redis cache hit the DB fallback prevents duplicates."""
    quarantine_id = await _quarantine_inventory_event(session)

    valid_payload = load_schema_file(
        Path("examples/events/valid/inventory_reserved_valid.json")
    )
    replay_svc = ReplayService(session)

    first = await replay_svc.replay(quarantine_id, valid_payload)
    assert first["idempotent"] is False

    fake = fakeredis.aioredis.FakeRedis(decode_responses=True)
    set_redis_client(fake)

    second = await replay_svc.replay(quarantine_id, valid_payload)
    assert second["idempotent"] is True
    assert second["replay_job_id"] == first["replay_job_id"]

    await fake.aclose()


@pytest.mark.asyncio
async def test_mid_replay_schema_change_requires_current_contract(session):
    await seed_data()

    invalid_payload = load_schema_file(
        Path("examples/events/invalid/inventory_reserved_missing_sku.json")
    )
    process = EventProcessingService(session)
    result = await process.ingest_event(
        {
            "producer": "inventory-service",
            "event_type": "inventory_reserved",
            "event_version": "1.0",
            "payload": invalid_payload,
        }
    )
    quarantine_id = result["quarantine_id"]

    repo = Repository(session)
    registry = ContractRegistryService(repo)

    v2_schema = {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "type": "object",
        "properties": {
            "event_type": {"type": "string", "const": "inventory_reserved"},
            "event_version": {"type": "string"},
            "reservation_id": {"type": "string"},
            "order_id": {"type": "string"},
            "sku": {"type": "string"},
            "quantity": {"type": "integer", "minimum": 1},
            "reserved_at": {"type": "string", "format": "date-time"},
            "warehouse_id": {"type": "string"},
        },
        "required": [
            "event_type",
            "event_version",
            "reservation_id",
            "order_id",
            "sku",
            "quantity",
            "reserved_at",
            "warehouse_id",
        ],
        "additionalProperties": False,
    }

    contract = await registry.get_contract("inventory_reserved")
    assert contract is not None
    for v in contract.versions:
        v.status = "deprecated"
    await session.commit()
    session.expire_all()

    await registry.create_contract_version(
        "inventory_reserved",
        {
            "version": "2.0",
            "schema_json": v2_schema,
            "status": "active",
            "example_valid_payload_json": {},
            "example_invalid_payload_json": {},
            "documentation": "v2 requires warehouse_id",
        },
    )
    session.expire_all()

    active = await registry.lookup_current_active("inventory_reserved")
    assert active is not None and active.version is not None
    assert active.version.version == "2.0"
    assert "warehouse_id" in active.version.schema_json.get("required", [])

    v1_only_payload = load_schema_file(
        Path("examples/events/valid/inventory_reserved_valid.json")
    )
    replay_svc = ReplayService(session)

    with pytest.raises(ValueError, match="still invalid"):
        await replay_svc.replay(quarantine_id, v1_only_payload)

    v2_payload = {
        "event_type": "inventory_reserved",
        "event_version": "2.0",
        "reservation_id": "res_123",
        "order_id": "ord_123",
        "sku": "sku_1",
        "quantity": 2,
        "reserved_at": "2026-07-03T12:03:00Z",
        "warehouse_id": "wh_west_1",
    }
    ok = await replay_svc.replay(quarantine_id, v2_payload)
    assert ok["status"] == "replayed"
    assert ok["idempotent"] is False
