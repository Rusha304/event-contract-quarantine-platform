from __future__ import annotations

import pytest
from event_guardian.cli import seed_data


@pytest.mark.asyncio
async def test_health_and_contracts_endpoints(client):
    await seed_data()
    health = await client.get("/health")
    contracts = await client.get("/api/contracts")
    assert health.status_code == 200
    assert contracts.status_code == 200
    assert contracts.json()


@pytest.mark.asyncio
async def test_events_quarantine_and_aws_endpoints(client):
    await seed_data()
    payload = {
        "producer": "order-service",
        "event_type": "order_created",
        "event_version": "1.0",
        "payload": {
            "event_type": "order_created",
            "event_version": "1.0",
            "order_id": "ord_123",
            "user_id": "user_456",
            "amount": "149.99 dollars",
            "currency": "USD",
            "created_at": "2026-07-03T12:00:00Z",
            "items": [{"sku": "sku_1", "quantity": 2}],
        },
    }
    response = await client.post("/api/events", json=payload)
    assert response.status_code == 200
    assert response.json()["valid"] is False

    quarantine = await client.get("/api/quarantine")
    aws_health = await client.get("/api/aws/health")
    dashboard = await client.get("/api/dashboard/summary")
    assert quarantine.status_code == 200
    assert aws_health.status_code == 200
    assert dashboard.status_code == 200
