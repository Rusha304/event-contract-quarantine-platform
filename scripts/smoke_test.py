from __future__ import annotations

import asyncio
import json
from pathlib import Path

from event_guardian.aws.s3_reports import S3ReportStorage
from event_guardian.aws.sqs_quarantine import SQSService
from event_guardian.cli import seed_data
from event_guardian.main import app
from event_guardian.quarantine.service import EventProcessingService
from event_guardian.reports.generator import ReportGenerator
from event_guardian.storage.database import AsyncSessionLocal, init_db
from httpx import ASGITransport, AsyncClient

try:
    from scripts.generate_sample_data import main as generate_data
except ModuleNotFoundError:  # pragma: no cover - direct script execution path
    from generate_sample_data import main as generate_data


async def _run() -> None:
    generate_data()
    await init_db()
    await seed_data()
    sqs = SQSService()
    sqs.purge()
    async with AsyncSessionLocal() as session:
        service = EventProcessingService(session)
        valid_payload = json.loads(Path("examples/events/valid/order_created_valid.json").read_text())
        invalid_payload = json.loads(Path("examples/events/invalid/order_created_amount_string.json").read_text())
        valid_result = await service.ingest_event({"producer": "order-service", "event_type": valid_payload["event_type"], "event_version": valid_payload["event_version"], "payload": valid_payload})
        invalid_result = await service.ingest_event({"producer": "order-service", "event_type": invalid_payload["event_type"], "event_version": invalid_payload["event_version"], "payload": invalid_payload})
        assert valid_result["valid"] is True
        assert invalid_result["valid"] is False
        assert invalid_result["quarantine_id"] is not None
        report = await ReportGenerator(session).generate_report("validation-trend", "json")
        assert report["s3_key"]
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        health = await client.get("/health")
        dashboard = await client.get("/api/dashboard/summary")
        aws = await client.get("/api/aws/health")
        assert health.status_code == 200
        assert dashboard.status_code == 200
        assert aws.status_code == 200
        aws_payload = aws.json()
        if aws_payload.get("ok"):
            messages = sqs.inspect_messages()
            assert any(
                message["body"].get("validation_id") == invalid_result["validation_id"]
                for message in messages
            )
            assert not str(report["s3_bucket"]).endswith("-fallback")
            assert S3ReportStorage().health().get("ok") is True
    print("Smoke test passed.")


def main() -> None:
    asyncio.run(_run())


if __name__ == "__main__":
    main()
