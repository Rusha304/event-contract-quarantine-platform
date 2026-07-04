from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from event_guardian.api.schemas import CorrectedPayloadRequest, QuarantineStatusPayload
from event_guardian.quarantine.replay import ReplayService
from event_guardian.quarantine.service import EventProcessingService
from event_guardian.quarantine.status import IGNORED
from event_guardian.storage.database import get_session

router = APIRouter(prefix="/api/quarantine", tags=["quarantine"])


@router.get("")
async def list_quarantine(session: AsyncSession = Depends(get_session)):
    return await EventProcessingService(session).list_quarantine()


@router.get("/{quarantine_id}")
async def quarantine_detail(quarantine_id: str, session: AsyncSession = Depends(get_session)):
    detail = await EventProcessingService(session).quarantine_detail(quarantine_id)
    if not detail:
        raise HTTPException(status_code=404, detail="Quarantine record not found")
    return detail


@router.post("/{quarantine_id}/status")
async def update_quarantine_status(quarantine_id: str, payload: QuarantineStatusPayload, session: AsyncSession = Depends(get_session)):
    try:
        return await EventProcessingService(session).update_quarantine_status(quarantine_id, payload.status, payload.notes)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/{quarantine_id}/revalidate")
async def revalidate_quarantine(quarantine_id: str, payload: CorrectedPayloadRequest, session: AsyncSession = Depends(get_session)):
    try:
        return await ReplayService(session).revalidate(quarantine_id, payload.payload)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/{quarantine_id}/replay")
async def replay_quarantine(quarantine_id: str, payload: CorrectedPayloadRequest, session: AsyncSession = Depends(get_session)):
    try:
        return await ReplayService(session).replay(quarantine_id, payload.payload)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/{quarantine_id}/ignore")
async def ignore_quarantine(quarantine_id: str, session: AsyncSession = Depends(get_session)):
    try:
        return await EventProcessingService(session).update_quarantine_status(quarantine_id, IGNORED)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
