"""High-value tests to improve branch/statement coverage across API routes and utilities."""

from __future__ import annotations

from pathlib import Path

import pytest
from event_guardian.cli import seed_data
from event_guardian.reports.html_report import write_html_report
from event_guardian.utils.json_utils import to_jsonable


# ── Utility tests ──────────────────────────────────────────────────────


class TestJsonUtils:
    def test_to_jsonable_dict(self):
        result = to_jsonable({"key": "value", "num": 42})
        assert result == {"key": "value", "num": 42}

    def test_to_jsonable_nested(self):
        result = to_jsonable({"a": [1, 2, {"b": True}]})
        assert result["a"][2]["b"] is True

    def test_to_jsonable_none(self):
        assert to_jsonable(None) is None


class TestHtmlReport:
    def test_write_html_report(self, tmp_path):
        out = tmp_path / "report.html"
        payload = {
            "title": "Test Report",
            "generated_at": "2026-07-29T00:00:00Z",
            "summary": {"total": 10, "failed": 2},
            "recommended_actions": ["Fix schema A", "Review producer B"],
        }
        write_html_report(out, payload)
        html = out.read_text()
        assert "Test Report" in html
        assert "Fix schema A" in html
        assert "total" in html


# ── Consumer routes ────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_list_consumers(client):
    await seed_data()
    resp = await client.get("/api/consumers")
    assert resp.status_code == 200
    items = resp.json()
    assert isinstance(items, list)
    if items:
        assert "name" in items[0]
        assert "consumed_events" in items[0]


@pytest.mark.asyncio
async def test_get_consumer_found(client):
    await seed_data()
    listing = await client.get("/api/consumers")
    items = listing.json()
    if items:
        name = items[0]["name"]
        resp = await client.get(f"/api/consumers/{name}")
        assert resp.status_code == 200
        assert resp.json()["name"] == name


@pytest.mark.asyncio
async def test_get_consumer_not_found(client):
    resp = await client.get("/api/consumers/nonexistent-consumer-xyz")
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_impact_analyze(client):
    await seed_data()
    payload = {
        "event_type": "order_created",
        "payload": {"order_id": "test"},
        "changed_fields": ["amount"],
    }
    resp = await client.post("/api/impact/analyze", json=payload)
    assert resp.status_code == 200


# ── Producer routes ────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_list_producers(client):
    await seed_data()
    resp = await client.get("/api/producers")
    assert resp.status_code == 200
    items = resp.json()
    assert isinstance(items, list)


@pytest.mark.asyncio
async def test_get_producer_found(client):
    await seed_data()
    listing = await client.get("/api/producers")
    items = listing.json()
    if items:
        name = items[0]["name"]
        resp = await client.get(f"/api/producers/{name}")
        assert resp.status_code == 200
        assert resp.json()["name"] == name


@pytest.mark.asyncio
async def test_get_producer_not_found(client):
    resp = await client.get("/api/producers/nonexistent-producer-xyz")
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_producer_quality(client):
    await seed_data()
    listing = await client.get("/api/producers")
    items = listing.json()
    if items:
        name = items[0]["name"]
        resp = await client.get(f"/api/producers/{name}/quality")
        assert resp.status_code == 200


@pytest.mark.asyncio
async def test_producer_errors(client):
    await seed_data()
    listing = await client.get("/api/producers")
    items = listing.json()
    if items:
        name = items[0]["name"]
        resp = await client.get(f"/api/producers/{name}/errors")
        assert resp.status_code == 200


# ── Quarantine routes ─────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_quarantine_detail_not_found(client):
    resp = await client.get("/api/quarantine/nonexistent-id")
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_quarantine_status_update_not_found(client):
    resp = await client.post(
        "/api/quarantine/nonexistent-id/status",
        json={"status": "investigating", "notes": "test"},
    )
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_quarantine_ignore_not_found(client):
    resp = await client.post("/api/quarantine/nonexistent-id/ignore")
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_quarantine_revalidate_not_found(client):
    resp = await client.post(
        "/api/quarantine/nonexistent-id/revalidate",
        json={"payload": {}},
    )
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_quarantine_replay_not_found(client):
    resp = await client.post(
        "/api/quarantine/nonexistent-id/replay",
        json={"payload": {}},
    )
    assert resp.status_code == 400


# ── Report routes ──────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_list_reports(client):
    await seed_data()
    resp = await client.get("/api/reports")
    assert resp.status_code == 200
    assert isinstance(resp.json(), list)


@pytest.mark.asyncio
async def test_get_report_not_found(client):
    resp = await client.get("/api/reports/nonexistent-report-id")
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_report_download_url_not_found(client):
    resp = await client.get("/api/reports/nonexistent-report-id/download-url")
    assert resp.status_code == 404


# ── Dashboard routes ──────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_dashboard_recent_activity(client):
    await seed_data()
    resp = await client.get("/api/dashboard/recent-activity")
    assert resp.status_code == 200
    items = resp.json()
    assert isinstance(items, list)


@pytest.mark.asyncio
async def test_dashboard_trends(client):
    await seed_data()
    resp = await client.get("/api/dashboard/trends")
    assert resp.status_code == 200
    data = resp.json()
    assert "event_validation_trend" in data
    assert "producer_quality_trend" in data


# ── Events routes ──────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_post_event_valid(client):
    await seed_data()
    payload = {
        "producer": "order-service",
        "event_type": "order_created",
        "event_version": "1.0",
        "payload": {
            "event_type": "order_created",
            "event_version": "1.0",
            "order_id": "ord_999",
            "user_id": "user_888",
            "amount": 49.99,
            "currency": "USD",
            "created_at": "2026-07-29T10:00:00Z",
            "items": [{"sku": "sku_test", "quantity": 1}],
        },
    }
    resp = await client.post("/api/events", json=payload)
    assert resp.status_code == 200


@pytest.mark.asyncio
async def test_post_event_batch(client):
    await seed_data()
    payload = {
        "events": [
            {
                "producer": "order-service",
                "event_type": "order_created",
                "event_version": "1.0",
                "payload": {
                    "event_type": "order_created",
                    "event_version": "1.0",
                    "order_id": "ord_b1",
                    "user_id": "user_b1",
                    "amount": 10.00,
                    "currency": "USD",
                    "created_at": "2026-07-29T11:00:00Z",
                    "items": [{"sku": "sku_b1", "quantity": 1}],
                },
            }
        ]
    }
    resp = await client.post("/api/events/batch", json=payload)
    assert resp.status_code == 200


@pytest.mark.asyncio
async def test_recent_events(client):
    resp = await client.get("/api/events/recent")
    assert resp.status_code == 200
    assert isinstance(resp.json(), list)


@pytest.mark.asyncio
async def test_validation_results(client):
    resp = await client.get("/api/events/validation-results")
    assert resp.status_code == 200
    assert isinstance(resp.json(), list)


# ── Generate report ───────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_generate_report(client):
    await seed_data()
    resp = await client.post(
        "/api/reports/generate",
        json={"type": "quarantine-summary", "format": "markdown"},
    )
    assert resp.status_code == 200
