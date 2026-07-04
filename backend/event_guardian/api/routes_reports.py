from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from event_guardian.api.schemas import ReportGeneratePayload
from event_guardian.aws.s3_reports import S3ReportStorage
from event_guardian.reports.generator import ReportGenerator
from event_guardian.storage.database import get_session
from event_guardian.storage.repository import Repository

router = APIRouter(prefix="/api/reports", tags=["reports"])


@router.post("/generate")
async def generate_report(payload: ReportGeneratePayload, session: AsyncSession = Depends(get_session)):
    return await ReportGenerator(session).generate_report(payload.type, payload.format)


@router.get("")
async def list_reports(session: AsyncSession = Depends(get_session)):
    items = await Repository(session).list_reports()
    return [
        {
            "id": item.id,
            "report_type": item.report_type,
            "title": item.title,
            "format": item.format,
            "local_path": item.local_path,
            "s3_bucket": item.s3_bucket,
            "s3_key": item.s3_key,
            "generated_at": item.generated_at.isoformat(),
            "metadata": item.metadata_json,
        }
        for item in items
    ]


@router.get("/{report_id}")
async def get_report(report_id: str, session: AsyncSession = Depends(get_session)):
    item = await Repository(session).get_report(report_id)
    if not item:
        raise HTTPException(status_code=404, detail="Report not found")
    return {
        "id": item.id,
        "report_type": item.report_type,
        "title": item.title,
        "format": item.format,
        "local_path": item.local_path,
        "s3_bucket": item.s3_bucket,
        "s3_key": item.s3_key,
        "generated_at": item.generated_at.isoformat(),
        "metadata": item.metadata_json,
    }


@router.get("/{report_id}/download-url")
async def report_download_url(report_id: str, session: AsyncSession = Depends(get_session)):
    item = await Repository(session).get_report(report_id)
    if not item or not item.s3_key:
        raise HTTPException(status_code=404, detail="Report not found")
    return {"download_url": S3ReportStorage().download_url(item.s3_key)}
