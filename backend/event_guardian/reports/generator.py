from __future__ import annotations

from pathlib import Path
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from event_guardian.aws.s3_reports import S3ReportStorage
from event_guardian.consumers.impact import analyze_consumer_impact
from event_guardian.producers.analytics import detect_anomalies, group_validation_errors
from event_guardian.producers.quality import calculate_quality_snapshot
from event_guardian.reports.html_report import write_html_report
from event_guardian.reports.json_report import write_json_report
from event_guardian.reports.markdown_report import write_markdown_report
from event_guardian.storage.repository import Repository
from event_guardian.utils.time import utc_now


class ReportGenerator:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.repository = Repository(session)
        self.storage = S3ReportStorage()

    async def _base_payload(self, report_type: str) -> dict[str, Any]:
        results = list(await self.repository.list_validation_results(limit=500))
        quarantine = list(await self.repository.list_quarantined_events())
        consumers = list(await self.repository.list_consumers())
        producers = list(await self.repository.list_producers())
        quality = {producer.name: calculate_quality_snapshot(producer.name, [item for item in results if item.producer == producer.name]) for producer in producers}
        affected = [analyze_consumer_impact(consumers, item.event_type, item.raw_payload_json) for item in quarantine[:10]]
        summary = {
            "total_events": len(results),
            "invalid_events": sum(1 for item in results if not item.valid),
            "quarantined_events": len(quarantine),
            "producers_tracked": len(producers),
        }
        actions = [
            "Fix the highest-volume producer errors first.",
            "Replay corrected quarantined events only after validation passes.",
            "Review affected consumers before activating breaking schema changes.",
        ]
        return {
            "title": f"{report_type.replace('-', ' ').title()} Report",
            "generated_at": utc_now().isoformat(),
            "summary": summary,
            "top_issues": group_validation_errors(results),
            "affected_producers": quality,
            "affected_consumers": affected,
            "recommended_actions": actions,
            "anomalies": detect_anomalies(results, min_event_count=5),
        }

    async def generate_report(self, report_type: str, report_format: str = "json") -> dict[str, Any]:
        payload = await self._base_payload(report_type)
        extension = "json" if report_format == "json" else ("md" if report_format == "markdown" else "html")
        reports_dir = Path("reports/generated")
        reports_dir.mkdir(parents=True, exist_ok=True)
        filename = f"{report_type}-{utc_now().strftime('%Y%m%d%H%M%S')}.{extension}"
        local_path = reports_dir / filename
        if report_format == "json":
            write_json_report(local_path, payload)
        elif report_format == "markdown":
            write_markdown_report(local_path, payload)
        else:
            write_html_report(local_path, payload)
        s3_key = f"reports/{utc_now().strftime('%Y/%m')}/{filename}"
        upload = self.storage.upload_report(local_path, s3_key)
        record = await self.repository.create_report(
            {
                "report_type": report_type,
                "title": payload["title"],
                "format": report_format,
                "local_path": str(local_path),
                "s3_bucket": upload["bucket"],
                "s3_key": upload["key"],
                "metadata_json": payload,
            }
        )
        return {
            "id": record.id,
            "report_type": record.report_type,
            "title": record.title,
            "format": record.format,
            "local_path": record.local_path,
            "s3_bucket": record.s3_bucket,
            "s3_key": record.s3_key,
            "generated_at": record.generated_at.isoformat(),
            "metadata": record.metadata_json,
        }
