from __future__ import annotations

from typing import Any

import structlog
from sqlalchemy.ext.asyncio import AsyncSession

from event_guardian.aws.cloudwatch_metrics import CloudWatchMetricsPublisher
from event_guardian.aws.sqs_quarantine import SQSService
from event_guardian.consumers.impact import analyze_consumer_impact
from event_guardian.contracts.registry import ContractRegistryService
from event_guardian.producers.analytics import detect_anomalies, group_validation_errors
from event_guardian.producers.quality import calculate_quality_snapshot
from event_guardian.quarantine.status import FIXED, IGNORED, OPEN
from event_guardian.storage.repository import Repository
from event_guardian.streaming.publisher import RedpandaPublisher
from event_guardian.streaming.topics import (
    producer_quality_topic_name,
    quarantine_topic_name,
    valid_topic_name,
)
from event_guardian.utils.time import utc_now
from event_guardian.validation.engine import ValidationEngine

logger = structlog.get_logger(__name__)


class EventProcessingService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.repository = Repository(session)
        self.registry = ContractRegistryService(self.repository)
        self.validator = ValidationEngine()
        self.publisher = RedpandaPublisher()
        self.sqs = SQSService()
        self.metrics = CloudWatchMetricsPublisher()

    async def ingest_event(self, payload: dict[str, Any]) -> dict[str, Any]:
        event_type = payload["event_type"]
        event_version = payload["event_version"]
        producer = payload["producer"]
        event_payload = payload["payload"]
        lookup = await self.registry.lookup(event_type, event_version)
        outcome = self.validator.validate_contract_payload(
            lookup_result=lookup,
            event_type=event_type,
            event_version=event_version,
            payload=event_payload,
        )
        routed_to = valid_topic_name(event_type) if outcome.valid else quarantine_topic_name()
        if outcome.redpanda_topic:
            # A valid event is only kept in Kafka, so the caller must hear about a
            # failure. An invalid one is saved in Postgres below.
            await self.publisher.publish(outcome.redpanda_topic, payload, required=outcome.valid)

        sqs_message_id = None
        quarantine_id = None
        validation_record = await self.repository.create_validation_result(
            {
                "event_type": event_type,
                "event_version": event_version,
                "producer": producer,
                "valid": outcome.valid,
                "severity": outcome.severity,
                "schema_version_id": outcome.schema_version_id,
                "validation_errors_json": [item.model_dump() for item in outcome.validation_errors],
                "validation_time_ms": outcome.validation_time_ms,
                "routed_to": routed_to,
                "redpanda_topic": outcome.redpanda_topic,
                "sqs_message_id": None,
            }
        )
        if not outcome.valid:
            quarantine_message = {
                "validation_id": validation_record.id,
                "event_type": event_type,
                "event_version": event_version,
                "producer": producer,
                "severity": outcome.severity,
                "validation_errors": [item.model_dump() for item in outcome.validation_errors],
                "timestamp": utc_now().isoformat(),
                "replay_available": True,
            }
            sqs_message_id = self.sqs.send_quarantine_event(quarantine_message)
            quarantine = await self.repository.create_quarantined_event(
                {
                    "validation_result_id": validation_record.id,
                    "event_type": event_type,
                    "event_version": event_version,
                    "producer": producer,
                    "raw_payload_json": event_payload,
                    "corrected_payload_json": None,
                    "validation_errors_json": [item.model_dump() for item in outcome.validation_errors],
                    "severity": outcome.severity,
                    "status": OPEN,
                    "occurrence_count": 1,
                    "first_seen_at": utc_now(),
                    "last_seen_at": utc_now(),
                    "resolved_at": None,
                    "replayed_at": None,
                    "sqs_message_id": sqs_message_id,
                    "redpanda_topic": quarantine_topic_name(),
                    "notes": "",
                }
            )
            quarantine_id = quarantine.id
            validation_record.sqs_message_id = sqs_message_id
            self.session.add(validation_record)
            await self.session.commit()
        await self._update_metrics_and_quality(producer, event_type, outcome)

        consumers = await self.repository.list_consumers()
        impact = analyze_consumer_impact(consumers, event_type, event_payload)
        return {
            "validation_id": validation_record.id,
            "valid": outcome.valid,
            "event_type": event_type,
            "event_version": event_version,
            "producer": producer,
            "schema_version_id": outcome.schema_version_id,
            "validation_errors": [item.model_dump() for item in outcome.validation_errors],
            "severity": outcome.severity,
            "validation_time_ms": outcome.validation_time_ms,
            "routed_to": routed_to,
            "quarantine_id": quarantine_id,
            "redpanda_topic": outcome.redpanda_topic,
            "sqs_message_id": sqs_message_id,
            "created_at": validation_record.created_at.isoformat(),
            "affected_consumers": impact["affected_consumers"],
        }

    async def ingest_batch(self, batch: list[dict[str, Any]]) -> list[dict[str, Any]]:
        return [await self.ingest_event(item) for item in batch]

    async def _update_metrics_and_quality(self, producer: str, event_type: str, outcome) -> None:
        base_dimensions = {"Environment": "local", "EventType": event_type, "Producer": producer, "Severity": outcome.severity}
        self.metrics.publish_metric("EventsIngested", 1, base_dimensions)
        self.metrics.publish_metric("ValidationLatencyMs", outcome.validation_time_ms, base_dimensions, unit="Milliseconds")
        if outcome.valid:
            self.metrics.publish_metric("EventsValid", 1, base_dimensions)
        else:
            self.metrics.publish_metric("EventsInvalid", 1, base_dimensions)
            self.metrics.publish_metric("EventsQuarantined", 1, base_dimensions)
            self.metrics.publish_metric("ProducerErrors", 1, base_dimensions)

        results = [
            row
            for row in await self.repository.list_validation_results(limit=500)
            if row.producer == producer
        ]
        snapshot_payload = calculate_quality_snapshot(producer, results)
        snapshot = await self.repository.create_quality_snapshot(
            {
                "producer": producer,
                "total_events": snapshot_payload["total_events"],
                "valid_events": snapshot_payload["valid_events"],
                "invalid_events": snapshot_payload["invalid_events"],
                "quality_score": snapshot_payload["quality_score"],
                "top_errors_json": snapshot_payload["top_errors_json"],
                "snapshot_at": utc_now(),
            }
        )
        self.metrics.publish_metric("ProducerQualityScore", snapshot.quality_score, {"Environment": "local", "Producer": producer})
        await self.publisher.publish(producer_quality_topic_name(), snapshot_payload)

    async def list_quarantine(self) -> list[dict[str, Any]]:
        items = await self.repository.list_quarantined_events()
        consumers = await self.repository.list_consumers()
        grouped_errors = group_validation_errors(await self.repository.list_validation_results(limit=500))
        return [
            {
                "id": item.id,
                "event_type": item.event_type,
                "event_version": item.event_version,
                "producer": item.producer,
                "severity": item.severity,
                "status": item.status,
                "occurrence_count": item.occurrence_count,
                "first_seen_at": item.first_seen_at.isoformat(),
                "last_seen_at": item.last_seen_at.isoformat(),
                "validation_errors": item.validation_errors_json,
                "affected_consumers": analyze_consumer_impact(consumers, item.event_type, item.raw_payload_json)["affected_consumers"],
                "sqs_message_id": item.sqs_message_id,
                "redpanda_topic": item.redpanda_topic,
                "grouping_hints": grouped_errors,
            }
            for item in items
        ]

    async def quarantine_detail(self, quarantine_id: str) -> dict[str, Any] | None:
        item = await self.repository.get_quarantined_event(quarantine_id)
        if not item:
            return None
        consumers = await self.repository.list_consumers()
        impact = analyze_consumer_impact(consumers, item.event_type, item.raw_payload_json)
        return {
            "id": item.id,
            "event_type": item.event_type,
            "event_version": item.event_version,
            "producer": item.producer,
            "raw_payload_json": item.raw_payload_json,
            "corrected_payload_json": item.corrected_payload_json,
            "validation_errors_json": item.validation_errors_json,
            "severity": item.severity,
            "status": item.status,
            "occurrence_count": item.occurrence_count,
            "first_seen_at": item.first_seen_at.isoformat(),
            "last_seen_at": item.last_seen_at.isoformat(),
            "resolved_at": item.resolved_at.isoformat() if item.resolved_at else None,
            "replayed_at": item.replayed_at.isoformat() if item.replayed_at else None,
            "sqs_message_id": item.sqs_message_id,
            "redpanda_topic": item.redpanda_topic,
            "notes": item.notes,
            "plain_english": item.validation_errors_json[0]["message"] if item.validation_errors_json else "This event is quarantined.",
            "affected_consumers": impact["affected_consumers"],
        }

    async def update_quarantine_status(self, quarantine_id: str, status: str, notes: str = "") -> dict[str, Any]:
        item = await self.repository.get_quarantined_event(quarantine_id)
        if not item:
            raise ValueError("Quarantine record not found")
        before = {"status": item.status, "notes": item.notes}
        item.status = status
        item.notes = notes or item.notes
        if status in {FIXED, IGNORED}:
            item.resolved_at = utc_now()
        await self.repository.update_quarantine(item)
        await self.repository.create_audit_log(
            {
                "actor": "system",
                "action": "quarantine_status_updated",
                "resource_type": "quarantine",
                "resource_id": item.id,
                "before_json": before,
                "after_json": {"status": item.status, "notes": item.notes},
            }
        )
        return {"id": item.id, "status": item.status, "notes": item.notes}

    async def producer_quality(self, producer: str) -> dict[str, Any]:
        snapshots = await self.repository.list_quality_snapshots(producer)
        results = [item for item in await self.repository.list_validation_results(limit=500) if item.producer == producer]
        latest = snapshots[0] if snapshots else None
        score = calculate_quality_snapshot(producer, results)
        anomalies = detect_anomalies(results, min_event_count=5)
        return {
            **score,
            "snapshots": [
                {
                    "quality_score": snap.quality_score,
                    "snapshot_at": snap.snapshot_at.isoformat(),
                }
                for snap in snapshots[:20]
            ],
            "current_snapshot": None if latest is None else {"quality_score": latest.quality_score, "snapshot_at": latest.snapshot_at.isoformat()},
            "anomalies": anomalies,
        }

    async def producer_quality_all(self) -> list[dict[str, Any]]:
        producers = await self.repository.list_producers()
        return [await self.producer_quality(producer.name) for producer in producers]
