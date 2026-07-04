from __future__ import annotations

from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from event_guardian.aws.cloudwatch_metrics import CloudWatchMetricsPublisher
from event_guardian.aws.sqs_quarantine import SQSService
from event_guardian.contracts.registry import ContractRegistryService
from event_guardian.quarantine.status import FIXED, REPLAYED
from event_guardian.storage.repository import Repository
from event_guardian.streaming.publisher import RedpandaPublisher
from event_guardian.streaming.topics import replay_topic_name, valid_topic_name
from event_guardian.utils.time import utc_now
from event_guardian.validation.engine import ValidationEngine


class ReplayService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.repository = Repository(session)
        self.registry = ContractRegistryService(self.repository)
        self.validator = ValidationEngine()
        self.publisher = RedpandaPublisher()
        self.sqs = SQSService()
        self.metrics = CloudWatchMetricsPublisher()

    async def revalidate(self, quarantine_id: str, corrected_payload: dict[str, Any]) -> dict[str, Any]:
        item = await self.repository.get_quarantined_event(quarantine_id)
        if not item:
            raise ValueError("Quarantine record not found")
        lookup = await self.registry.lookup(item.event_type, item.event_version)
        outcome = self.validator.validate_contract_payload(
            lookup_result=lookup,
            event_type=item.event_type,
            event_version=item.event_version,
            payload=corrected_payload,
        )
        item.corrected_payload_json = corrected_payload
        if outcome.valid:
            item.status = FIXED
            item.resolved_at = utc_now()
        await self.repository.update_quarantine(item)
        return {
            "quarantine_id": quarantine_id,
            "valid": outcome.valid,
            "validation_errors": [error.model_dump() for error in outcome.validation_errors],
            "severity": outcome.severity,
        }

    async def replay(self, quarantine_id: str, corrected_payload: dict[str, Any]) -> dict[str, Any]:
        validation = await self.revalidate(quarantine_id, corrected_payload)
        if not validation["valid"]:
            raise ValueError("Corrected payload is still invalid and cannot be replayed.")
        item = await self.repository.get_quarantined_event(quarantine_id)
        if item is None:
            raise ValueError("Quarantine record not found")
        payload = {
            "event_type": item.event_type,
            "event_version": item.event_version,
            "producer": item.producer,
            "payload": corrected_payload,
        }
        await self.publisher.publish(valid_topic_name(item.event_type), payload)
        replay_message_id = self.sqs.send_replay_event({"quarantine_id": quarantine_id, "event_type": item.event_type, "producer": item.producer})
        item.status = REPLAYED
        item.replayed_at = utc_now()
        await self.repository.update_quarantine(item)
        replay_job = await self.repository.create_replay_job(
            {
                "quarantine_id": quarantine_id,
                "status": "replayed",
                "corrected_payload_json": corrected_payload,
                "replay_topic": replay_topic_name(),
                "replayed_at": utc_now(),
                "error_message": None,
            }
        )
        await self.repository.create_audit_log(
            {
                "actor": "system",
                "action": "quarantine_replayed",
                "resource_type": "quarantine",
                "resource_id": quarantine_id,
                "before_json": {"status": FIXED},
                "after_json": {"status": REPLAYED},
            }
        )
        self.metrics.publish_metric("EventsReplayed", 1, {"Environment": "local", "EventType": item.event_type, "Producer": item.producer})
        return {"quarantine_id": quarantine_id, "replay_job_id": replay_job.id, "sqs_message_id": replay_message_id, "status": REPLAYED}
