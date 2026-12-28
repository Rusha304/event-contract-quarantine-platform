"""Send events, replay them, and count every one while pods are being killed.

pod_kill_mid_replay.sh runs this inside the cluster and kills pods in two phases:

  INGEST  Half of the events are valid and half are not. They all go to
          events.raw while the gateway pods are killed.
  REPLAY  Each invalid event is corrected and replayed through the API while the
          backend pods are killed. Failed requests are retried, as a client would.

The result comes from the data itself, not from pod status. It passes only if:

  * every invalid event is in Postgres exactly once and marked as replayed
  * every event, replayed or not, is on the valid-event Kafka topic
"""

from __future__ import annotations

import asyncio
import json
import os
import sys
import time
import uuid
from collections import Counter

import httpx
from aiokafka import AIOKafkaConsumer, AIOKafkaProducer, TopicPartition
from aiokafka.admin import AIOKafkaAdminClient, NewTopic
from aiokafka.errors import TopicAlreadyExistsError
from event_guardian.config import get_settings
from event_guardian.storage.database import AsyncSessionLocal
from event_guardian.storage.models import QuarantinedEvent, ReplayJob
from sqlalchemy import select

BACKEND_URL = os.environ.get("BACKEND_URL", "http://localhost:8000")
PER_KIND = int(os.environ.get("EVENTS", "100"))  # this many valid and this many invalid
DELAY = float(os.environ.get("DELAY_SECONDS", "0.1"))
TIMEOUT = float(os.environ.get("TIMEOUT_SECONDS", "240"))

BROKERS = get_settings().redpanda_bootstrap_servers
EVENT_TYPE = f"chaos_{uuid.uuid4().hex[:8]}"  # new topic and rows for every run
VALID_TOPIC = f"events.valid.{EVENT_TYPE}"
SCHEMA = {
    "type": "object",
    "properties": {"id": {"type": "string"}, "amount": {"type": "integer"}},
    "required": ["id", "amount"],
}


def say(message: str) -> None:
    print(message, flush=True)


async def wait_until(what: str, check) -> None:
    deadline = time.monotonic() + TIMEOUT
    while time.monotonic() < deadline:
        if await check():
            return
        await asyncio.sleep(1)
    raise TimeoutError(f"timed out waiting for {what}")


async def create_topics() -> None:
    admin = AIOKafkaAdminClient(bootstrap_servers=BROKERS)
    await admin.start()
    try:
        for name in ("events.raw", VALID_TOPIC):
            try:
                await admin.create_topics([NewTopic(name, num_partitions=1, replication_factor=1)])
            except TopicAlreadyExistsError:
                pass
    finally:
        await admin.close()


async def read_valid_topic() -> list[tuple[str, str | None]]:
    """Return (event ID, replay header) for every message on the valid topic."""
    consumer = AIOKafkaConsumer(bootstrap_servers=BROKERS, enable_auto_commit=False)
    await consumer.start()
    try:
        partition = TopicPartition(VALID_TOPIC, 0)
        consumer.assign([partition])
        await consumer.seek_to_beginning(partition)
        end = (await consumer.end_offsets([partition]))[partition]
        found = []
        while await consumer.position(partition) < end:
            for messages in (await consumer.getmany(timeout_ms=1000)).values():
                for message in messages:
                    header = dict(message.headers).get("event-id")
                    event_id = json.loads(message.value)["payload"]["id"]
                    found.append((event_id, header.decode() if header else None))
        return found
    finally:
        await consumer.stop()


async def quarantine_rows() -> list[QuarantinedEvent]:
    async with AsyncSessionLocal() as session:
        stmt = select(QuarantinedEvent).where(QuarantinedEvent.event_type == EVENT_TYPE)
        return list((await session.scalars(stmt)).all())


def event(event_id: str, amount: object) -> bytes:
    return json.dumps(
        {
            "event_type": EVENT_TYPE,
            "event_version": "1.0",
            "producer": "chaos-test",
            "payload": {"id": event_id, "amount": amount},
        }
    ).encode()


async def ingest(producer: AIOKafkaProducer) -> tuple[set[str], set[str]]:
    valid, invalid = set(), set()
    for i in range(1, PER_KIND * 2 + 1):
        event_id = f"event-{i}"
        if i % 2:
            valid.add(event_id)
            await producer.send_and_wait("events.raw", event(event_id, i))
        else:
            invalid.add(event_id)
            await producer.send_and_wait("events.raw", event(event_id, "not a number"))
        say(f"INGEST {i}/{PER_KIND * 2}")
        await asyncio.sleep(DELAY)
    return valid, invalid


async def replay_all(client: httpx.AsyncClient, rows: list[QuarantinedEvent]) -> int:
    """Replay every row, retrying until the API confirms it. Returns failed attempts."""
    failed_attempts = 0
    for done, row in enumerate(rows, start=1):
        corrected = {"id": row.raw_payload_json["payload"]["id"], "amount": 1}
        deadline = time.monotonic() + TIMEOUT
        while True:
            try:
                response = await client.post(
                    f"/api/quarantine/{row.id}/replay", json={"payload": corrected}
                )
                if response.status_code == 200:
                    break
                problem = f"HTTP {response.status_code}"
            except httpx.TransportError as exc:
                problem = type(exc).__name__
            failed_attempts += 1
            if time.monotonic() > deadline:
                raise TimeoutError(f"could not replay {row.id}: {problem}")
            await asyncio.sleep(0.5)
        say(f"REPLAY {done}/{len(rows)}")
        await asyncio.sleep(DELAY)
    return failed_attempts


async def main() -> int:
    await create_topics()
    producer = AIOKafkaProducer(bootstrap_servers=BROKERS, acks="all")
    await producer.start()
    async with httpx.AsyncClient(base_url=BACKEND_URL, timeout=15) as client:
        try:
            contract = {
                "event_type": EVENT_TYPE,
                "owner_team": "chaos",
                "version": "1.0",
                "status": "active",
                "schema_json": SCHEMA,
            }
            (await client.post("/api/contracts", json=contract)).raise_for_status()

            # Wait until the gateway has loaded the new contract.
            probes: set[str] = set()

            async def gateway_ready() -> bool:
                probes.add(f"probe-{len(probes)}")
                await producer.send_and_wait("events.raw", event(f"probe-{len(probes) - 1}", 1))
                return bool(await read_valid_topic())

            await wait_until("the gateway to load the contract", gateway_ready)
            say(f"READY {EVENT_TYPE}")

            valid, invalid = await ingest(producer)

            async def all_quarantined() -> bool:
                found = {row.raw_payload_json["payload"]["id"] for row in await quarantine_rows()}
                return invalid <= found

            await wait_until("invalid events to reach quarantine", all_quarantined)
            rows = [
                row
                for row in await quarantine_rows()
                if row.raw_payload_json["payload"]["id"] in invalid
            ]
            say(f"QUARANTINED {len(rows)} rows for {len(invalid)} invalid events")

            failed_attempts = await replay_all(client, rows)
        finally:
            await producer.stop()

    # Count everything again from Postgres and Kafka.
    rows = [r for r in await quarantine_rows() if r.raw_payload_json["payload"]["id"] in invalid]
    per_event = Counter(row.raw_payload_json["payload"]["id"] for row in rows)
    async with AsyncSessionLocal() as session:
        stmt = select(ReplayJob).where(ReplayJob.quarantine_id.in_([row.id for row in rows]))
        jobs = Counter(job.quarantine_id for job in (await session.scalars(stmt)).all())

    async def all_delivered() -> bool:
        return valid | invalid <= {event_id for event_id, _ in await read_valid_topic()}

    try:
        await wait_until("every event on the valid topic", all_delivered)
    except TimeoutError:
        pass  # reported below as missing events
    messages = [m for m in await read_valid_topic() if m[0] in valid | invalid]
    delivered = Counter(event_id for event_id, _ in messages)
    repeats = [event_id for event_id, count in delivered.items() if count > 1]
    unmarked = [
        event_id
        for event_id in repeats
        if event_id in invalid and len({m for m in messages if m[0] == event_id}) != 1
    ]

    result = {
        "events_sent": len(valid | invalid),
        "events_delivered": len(delivered),
        "events_missing": sorted((valid | invalid) - set(delivered)),
        "events_delivered_more_than_once": len(repeats),
        "replays_requested": len(invalid),
        "replays_marked_done": sum(row.status == "replayed" for row in rows),
        "duplicate_quarantine_rows": sum(count - 1 for count in per_event.values()),
        "duplicate_replay_jobs": sum(count - 1 for count in jobs.values()),
        "replay_repeats_without_same_event_id": len(unmarked),
        "replay_requests_that_failed_and_were_retried": failed_attempts,
    }
    say("SUMMARY " + json.dumps(result))
    passed = (
        not result["events_missing"]
        and result["replays_marked_done"] == result["replays_requested"] == len(rows)
        and not result["duplicate_quarantine_rows"]
        and not result["duplicate_replay_jobs"]
        and not unmarked
    )
    say("CHECK PASS" if passed else "CHECK FAIL")
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
