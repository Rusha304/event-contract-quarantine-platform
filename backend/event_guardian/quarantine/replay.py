from __future__ import annotations

import hashlib
import json
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from event_guardian.aws.cloudwatch_metrics import CloudWatchMetricsPublisher
from event_guardian.aws.sqs_quarantine import SQSService
from event_guardian.contracts.registry import ContractRegistryService
from event_guardian.quarantine.status import FIXED, REPLAYED
from event_guardian.redis_client import redis_get_safe, redis_set_safe
from event_guardian.storage.repository import Repository
from event_guardian.streaming.publisher import PublishError, RedpandaPublisher
from event_guardian.streaming.topics import valid_topic_name
from event_guardian.utils.time import utc_now
from event_guardian.validation.engine import ValidationEngine

DEDUP_TTL_SECONDS = 60 * 60 * 24  # 24 hours


def _payload_hash(payload: dict[str, Any]) -> str:
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode()).hexdigest()


def _dedup_key(quarantine_id: str, payload_hash: str) -> str:
    return f"replay:dedup:{quarantine_id}:{payload_hash}"


class ReplayService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.repository = Repository(session)
        self.registry = ContractRegistryService(self.repository)
        self.validator = ValidationEngine()
        self.publisher = RedpandaPublisher()
        self.sqs = SQSService()
        self.metrics = CloudWatchMetricsPublisher()

    async def revalidate(
        self, quarantine_id: str, corrected_payload: dict[str, Any]
    ) -> dict[str, Any]:
        item = await self.repository.get_quarantined_event(quarantine_id)
        if not item:
            raise ValueError("Quarantine record not found")

        lookup = await self.registry.lookup_current_active(item.event_type)
        current_version = lookup.version.version if lookup and lookup.version else item.event_version

        outcome = self.validator.validate_contract_payload(
            lookup_result=lookup,
            event_type=item.event_type,
            event_version=current_version,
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
            "validated_against_version": current_version,
        }

    async def _check_idempotent(
        self, quarantine_id: str, corrected_payload: dict[str, Any]
    ) -> dict[str, Any] | None:
        """Return the previous replay result if this is a duplicate, else None."""
        ph = _payload_hash(corrected_payload)
        key = _dedup_key(quarantine_id, ph)

        cached = await redis_get_safe(key)
        if cached is not None:
            result = json.loads(cached)
            result["idempotent"] = True
            return result

        existing_job = await self.repository.find_replay_job_by_quarantine_and_payload(
            quarantine_id, corrected_payload
        )
        if existing_job is not None:
            result = {
                "quarantine_id": quarantine_id,
                "replay_job_id": existing_job.id,
                "sqs_message_id": None,
                "status": REPLAYED,
                "idempotent": True,
                "idempotency_key": key,
            }
            await redis_set_safe(key, DEDUP_TTL_SECONDS, json.dumps(result))
            return result

        return None

    async def replay(
        self, quarantine_id: str, corrected_payload: dict[str, Any]
    ) -> dict[str, Any]:
        """Send a corrected event back to Kafka.

        The event is marked as replayed only after Kafka confirms it. If the
        process dies before that, the event is still in quarantine and the replay
        can be tried again. If it dies between the confirmation and the commit,
        the retry sends the event a second time with the same ``event-id``.
        """
        dup = await self._check_idempotent(quarantine_id, corrected_payload)
        if dup is not None:
            return dup

        validation = await self.revalidate(quarantine_id, corrected_payload)
        if not validation["valid"]:
            raise ValueError("Corrected payload is still invalid and cannot be replayed.")

        item = await self.repository.lock_quarantined_event(quarantine_id)
        if item is None:
            raise ValueError("Quarantine record not found")

        # Another request may have finished this replay while we waited for the lock.
        dup = await self._check_idempotent(quarantine_id, corrected_payload)
        if dup is not None:
            await self.session.commit()  # release the lock
            return dup

        key = _dedup_key(quarantine_id, _payload_hash(corrected_payload))
        payload = {
            "event_type": item.event_type,
            "event_version": validation["validated_against_version"],
            "producer": item.producer,
            "payload": corrected_payload,
        }
        try:
            await self.publisher.publish(
                valid_topic_name(item.event_type), payload, required=True, event_id=key
            )
        except PublishError:
            await self.session.rollback()  # release the lock; the event stays in quarantine
            raise

        now = utc_now()
        previous_status = item.status
        item.status = REPLAYED
        item.replayed_at = now
        replay_job = await self.repository.complete_replay(
            item,
            replay_job={
                "quarantine_id": quarantine_id,
                "status": "replayed",
                "corrected_payload_json": corrected_payload,
                "replay_topic": valid_topic_name(item.event_type),
                "replayed_at": now,
                "error_message": None,
            },
            audit_log={
                "actor": "system",
                "action": "quarantine_replayed",
                "resource_type": "quarantine",
                "resource_id": quarantine_id,
                "before_json": {"status": previous_status},
                "after_json": {"status": REPLAYED},
            },
        )

        # The replay is saved. Everything below is notification and caching.
        replay_message_id = self.sqs.send_replay_event(
            {
                "quarantine_id": quarantine_id,
                "event_type": item.event_type,
                "producer": item.producer,
            }
        )
        self.metrics.publish_metric(
            "EventsReplayed",
            1,
            {
                "Environment": "local",
                "EventType": item.event_type,
                "Producer": item.producer,
            },
        )

        result: dict[str, Any] = {
            "quarantine_id": quarantine_id,
            "replay_job_id": replay_job.id,
            "sqs_message_id": replay_message_id,
            "status": REPLAYED,
            "idempotent": False,
            "idempotency_key": key,
        }

        await redis_set_safe(key, DEDUP_TTL_SECONDS, json.dumps(result))
        return result
