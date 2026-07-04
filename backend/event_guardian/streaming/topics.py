from __future__ import annotations

VALID_EVENT_TYPES = [
    "order_created",
    "payment_completed",
    "user_registered",
    "inventory_reserved",
    "refund_issued",
]


def valid_topic_name(event_type: str) -> str:
    return f"events.valid.{event_type}"


def quarantine_topic_name() -> str:
    return "events.quarantine"


def replay_topic_name() -> str:
    return "events.replay"


def schema_changes_topic_name() -> str:
    return "schema.changes"


def producer_quality_topic_name() -> str:
    return "producer.quality.events"


def all_topics() -> list[str]:
    return [
        "events.raw",
        quarantine_topic_name(),
        replay_topic_name(),
        schema_changes_topic_name(),
        producer_quality_topic_name(),
        *[valid_topic_name(name) for name in VALID_EVENT_TYPES],
    ]
