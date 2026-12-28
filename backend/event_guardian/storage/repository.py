from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from sqlalchemy import Select, desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from event_guardian.storage import models
from event_guardian.utils.ids import new_id
from event_guardian.utils.time import utc_now


class Repository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def list_contracts(self) -> Sequence[models.EventContract]:
        stmt = select(models.EventContract).options(selectinload(models.EventContract.versions)).order_by(models.EventContract.event_type)
        return (await self.session.scalars(stmt)).all()

    async def get_contract(self, event_type: str) -> models.EventContract | None:
        stmt = (
            select(models.EventContract)
            .where(models.EventContract.event_type == event_type)
            .options(selectinload(models.EventContract.versions))
        )
        return await self.session.scalar(stmt)

    async def get_active_contract_version(self, event_type: str) -> models.ContractVersion | None:
        stmt = (
            select(models.ContractVersion)
            .join(models.EventContract, models.ContractVersion.contract_id == models.EventContract.id)
            .where(
                models.EventContract.event_type == event_type,
                models.ContractVersion.status == "active",
            )
            .order_by(desc(models.ContractVersion.created_at))
            .limit(1)
        )
        return await self.session.scalar(stmt)

    async def get_contract_version(self, event_type: str, version: str) -> tuple[models.EventContract, models.ContractVersion] | None:
        stmt = (
            select(models.ContractVersion, models.EventContract)
            .join(models.EventContract, models.ContractVersion.contract_id == models.EventContract.id)
            .where(
                models.EventContract.event_type == event_type,
                models.ContractVersion.version == version,
            )
        )
        row = (await self.session.execute(stmt)).first()
        if row is None:
            return None
        version_model, contract = row
        return contract, version_model

    async def create_contract(
        self,
        *,
        event_type: str,
        owner_team: str,
        description: str,
        compatibility_mode: str,
        version: str,
        schema_json: dict[str, Any],
        status: str,
        example_valid_payload_json: dict[str, Any],
        example_invalid_payload_json: dict[str, Any],
        documentation: str,
    ) -> models.EventContract:
        contract = models.EventContract(
            id=new_id("ctr"),
            event_type=event_type,
            owner_team=owner_team,
            description=description,
            compatibility_mode=compatibility_mode,
        )
        contract.versions.append(
            models.ContractVersion(
                id=new_id("ver"),
                version=version,
                schema_json=schema_json,
                status=status,
                example_valid_payload_json=example_valid_payload_json,
                example_invalid_payload_json=example_invalid_payload_json,
                documentation=documentation,
            )
        )
        self.session.add(contract)
        await self.session.commit()
        await self.session.refresh(contract)
        return contract

    async def create_contract_version(
        self,
        contract: models.EventContract,
        *,
        version: str,
        schema_json: dict[str, Any],
        status: str,
        example_valid_payload_json: dict[str, Any],
        example_invalid_payload_json: dict[str, Any],
        documentation: str,
    ) -> models.ContractVersion:
        version_model = models.ContractVersion(
            id=new_id("ver"),
            contract_id=contract.id,
            version=version,
            schema_json=schema_json,
            status=status,
            example_valid_payload_json=example_valid_payload_json,
            example_invalid_payload_json=example_invalid_payload_json,
            documentation=documentation,
        )
        self.session.add(version_model)
        contract.versions.append(version_model)
        contract.updated_at = utc_now()
        await self.session.commit()
        await self.session.refresh(version_model)
        return version_model

    async def upsert_producer(self, payload: dict[str, Any]) -> models.Producer:
        existing = await self.session.scalar(select(models.Producer).where(models.Producer.name == payload["name"]))
        if existing:
            existing.owner_team = payload.get("owner_team", existing.owner_team)
            existing.service_tier = payload.get("service_tier", existing.service_tier)
            existing.description = payload.get("description", existing.description)
            await self.session.commit()
            return existing
        producer = models.Producer(id=new_id("prd"), **payload)
        self.session.add(producer)
        await self.session.commit()
        return producer

    async def upsert_consumer(self, payload: dict[str, Any]) -> models.Consumer:
        existing = await self.session.scalar(select(models.Consumer).where(models.Consumer.name == payload["name"]))
        if existing:
            existing.owner_team = payload.get("owner_team", existing.owner_team)
            existing.criticality = payload.get("criticality", existing.criticality)
            existing.description = payload.get("description", existing.description)
            existing.consumed_events_json = payload.get("consumed_events_json", existing.consumed_events_json)
            existing.required_fields_json = payload.get("required_fields_json", existing.required_fields_json)
            await self.session.commit()
            return existing
        consumer = models.Consumer(id=new_id("csm"), **payload)
        self.session.add(consumer)
        await self.session.commit()
        return consumer

    async def list_producers(self) -> Sequence[models.Producer]:
        return (await self.session.scalars(select(models.Producer).order_by(models.Producer.name))).all()

    async def get_producer(self, producer_name: str) -> models.Producer | None:
        return await self.session.scalar(select(models.Producer).where(models.Producer.name == producer_name))

    async def list_consumers(self) -> Sequence[models.Consumer]:
        return (await self.session.scalars(select(models.Consumer).order_by(models.Consumer.name))).all()

    async def get_consumer(self, consumer_name: str) -> models.Consumer | None:
        return await self.session.scalar(select(models.Consumer).where(models.Consumer.name == consumer_name))

    async def create_validation_result(self, payload: dict[str, Any]) -> models.ValidationResult:
        item = models.ValidationResult(id=new_id("val"), **payload)
        self.session.add(item)
        await self.session.commit()
        await self.session.refresh(item)
        return item

    async def list_validation_results(self, limit: int = 100) -> Sequence[models.ValidationResult]:
        stmt = select(models.ValidationResult).order_by(desc(models.ValidationResult.created_at)).limit(limit)
        return (await self.session.scalars(stmt)).all()

    async def list_recent_events(self, limit: int = 25) -> Sequence[models.ValidationResult]:
        return await self.list_validation_results(limit=limit)

    async def create_quarantined_event(self, payload: dict[str, Any]) -> models.QuarantinedEvent:
        item = models.QuarantinedEvent(id=new_id("qnt"), **payload)
        self.session.add(item)
        await self.session.commit()
        await self.session.refresh(item)
        return item

    async def list_quarantined_events(self) -> Sequence[models.QuarantinedEvent]:
        stmt = select(models.QuarantinedEvent).order_by(desc(models.QuarantinedEvent.last_seen_at))
        return (await self.session.scalars(stmt)).all()

    async def get_quarantined_event(self, quarantine_id: str) -> models.QuarantinedEvent | None:
        return await self.session.scalar(select(models.QuarantinedEvent).where(models.QuarantinedEvent.id == quarantine_id))

    async def lock_quarantined_event(self, quarantine_id: str) -> models.QuarantinedEvent | None:
        """Load the row and lock it until the next commit, so replays run one at a time."""
        stmt = (
            select(models.QuarantinedEvent)
            .where(models.QuarantinedEvent.id == quarantine_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        return await self.session.scalar(stmt)

    async def complete_replay(
        self,
        item: models.QuarantinedEvent,
        replay_job: dict[str, Any],
        audit_log: dict[str, Any],
    ) -> models.ReplayJob:
        """Save the status, replay job and audit log in one commit: all of them or none."""
        job = models.ReplayJob(id=new_id("rpl"), **replay_job)
        item.last_seen_at = utc_now()
        self.session.add_all([item, job, models.AuditLog(id=new_id("adt"), **audit_log)])
        await self.session.commit()
        return job

    async def update_quarantine(self, item: models.QuarantinedEvent) -> models.QuarantinedEvent:
        item.last_seen_at = utc_now()
        self.session.add(item)
        await self.session.commit()
        await self.session.refresh(item)
        return item

    async def create_replay_job(self, payload: dict[str, Any]) -> models.ReplayJob:
        item = models.ReplayJob(id=new_id("rpl"), **payload)
        self.session.add(item)
        await self.session.commit()
        await self.session.refresh(item)
        return item

    async def find_replay_job_by_quarantine_and_payload(
        self,
        quarantine_id: str,
        corrected_payload_json: dict[str, Any],
    ) -> models.ReplayJob | None:
        """DB fallback for idempotency: find an existing replay job with matching quarantine + payload."""
        stmt = (
            select(models.ReplayJob)
            .where(
                models.ReplayJob.quarantine_id == quarantine_id,
                models.ReplayJob.status == "replayed",
            )
            .order_by(desc(models.ReplayJob.created_at))
        )
        jobs = (await self.session.scalars(stmt)).all()
        for job in jobs:
            if job.corrected_payload_json == corrected_payload_json:
                return job
        return None

    async def create_audit_log(self, payload: dict[str, Any]) -> models.AuditLog:
        item = models.AuditLog(id=new_id("adt"), **payload)
        self.session.add(item)
        await self.session.commit()
        await self.session.refresh(item)
        return item

    async def create_report(self, payload: dict[str, Any]) -> models.Report:
        item = models.Report(id=new_id("rpt"), **payload)
        self.session.add(item)
        await self.session.commit()
        await self.session.refresh(item)
        return item

    async def list_reports(self) -> Sequence[models.Report]:
        stmt = select(models.Report).order_by(desc(models.Report.generated_at))
        return (await self.session.scalars(stmt)).all()

    async def get_report(self, report_id: str) -> models.Report | None:
        return await self.session.scalar(select(models.Report).where(models.Report.id == report_id))

    async def create_quality_snapshot(self, payload: dict[str, Any]) -> models.ProducerQualitySnapshot:
        item = models.ProducerQualitySnapshot(id=new_id("pqs"), **payload)
        self.session.add(item)
        await self.session.commit()
        await self.session.refresh(item)
        return item

    async def list_quality_snapshots(self, producer: str | None = None) -> Sequence[models.ProducerQualitySnapshot]:
        stmt: Select[Any] = select(models.ProducerQualitySnapshot).order_by(desc(models.ProducerQualitySnapshot.snapshot_at))
        if producer:
            stmt = stmt.where(models.ProducerQualitySnapshot.producer == producer)
        return (await self.session.scalars(stmt)).all()

    async def dashboard_counts(self) -> dict[str, int]:
        total_events = await self.session.scalar(select(func.count()).select_from(models.ValidationResult)) or 0
        valid_events = await self.session.scalar(select(func.count()).select_from(models.ValidationResult).where(models.ValidationResult.valid.is_(True))) or 0
        invalid_events = await self.session.scalar(select(func.count()).select_from(models.ValidationResult).where(models.ValidationResult.valid.is_(False))) or 0
        active_contracts = await self.session.scalar(select(func.count()).select_from(models.ContractVersion).where(models.ContractVersion.status == "active")) or 0
        reports_count = await self.session.scalar(select(func.count()).select_from(models.Report)) or 0
        return {
            "total_events": int(total_events),
            "valid_events": int(valid_events),
            "invalid_events": int(invalid_events),
            "active_contracts": int(active_contracts),
            "reports_count": int(reports_count),
        }
