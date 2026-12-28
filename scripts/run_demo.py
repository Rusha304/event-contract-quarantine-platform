from __future__ import annotations

import asyncio
import json

from event_guardian.cli import seed_data
from event_guardian.quarantine.service import EventProcessingService
from event_guardian.reports.generator import ReportGenerator
from event_guardian.storage.database import AsyncSessionLocal, init_db

try:
    from scripts.generate_sample_data import main as generate_data
    from scripts.init_localstack import main as init_localstack
except ModuleNotFoundError:  # pragma: no cover - direct script execution path
    from generate_sample_data import main as generate_data  # type: ignore[no-redef]
    from init_localstack import main as init_localstack  # type: ignore[no-redef]


def main() -> None:
    asyncio.run(_run())


async def _run() -> None:
    generate_data()
    await init_db()
    await seed_data()
    init_localstack()
    async with AsyncSessionLocal() as session:
        service = EventProcessingService(session)
        good = [
            ("order-service", "examples/events/valid/order_created_valid.json"),
            ("payment-service", "examples/events/valid/payment_completed_valid.json"),
        ]
        bad = [
            ("order-service", "examples/events/invalid/order_created_amount_string.json"),
            ("inventory-service", "examples/events/invalid/inventory_reserved_missing_sku.json"),
        ]
        import json as _json
        from pathlib import Path
        for producer, path in good + bad:
            payload = _json.loads(Path(path).read_text())
            await service.ingest_event({"producer": producer, "event_type": payload["event_type"], "event_version": payload["event_version"], "payload": payload})
        report = await ReportGenerator(session).generate_report("quarantine-summary", "html")
        print(json.dumps({
            "demo": "completed",
            "report": report,
            "frontend_url": "http://localhost:5173",
            "backend_docs": "http://localhost:8000/docs",
        }, indent=2))


if __name__ == "__main__":
    main()
