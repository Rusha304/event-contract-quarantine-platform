from __future__ import annotations

from pathlib import Path

import pytest
from event_guardian.cli import seed_data
from event_guardian.reports.generator import ReportGenerator


@pytest.mark.asyncio
async def test_report_generation_persists_metadata(session):
    await seed_data()
    report = await ReportGenerator(session).generate_report("quarantine-summary", "markdown")
    assert Path(report["local_path"]).exists()
    assert report["s3_key"]
    assert report["id"]
