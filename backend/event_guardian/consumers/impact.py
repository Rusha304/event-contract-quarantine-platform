from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from event_guardian.storage.models import Consumer


def analyze_consumer_impact(consumers: Sequence[Consumer], event_type: str, payload: dict[str, Any], changed_fields: set[str] | None = None) -> dict[str, Any]:
    changed_fields = changed_fields or set(payload.keys())
    affected = []
    for consumer in consumers:
        consumed_types = {item.get("event_type") for item in consumer.consumed_events_json}
        if event_type not in consumed_types:
            continue
        required_fields = set(consumer.required_fields_json.get(event_type, []))
        intersect = required_fields & changed_fields
        if intersect:
            affected.append(
                {
                    "consumer": consumer.name,
                    "owner_team": consumer.owner_team,
                    "criticality": consumer.criticality,
                    "impact_level": "high" if consumer.criticality in {"high", "critical"} else "medium",
                    "why": f"Consumer relies on fields {sorted(intersect)} for `{event_type}`.",
                    "suggested_communication": f"Notify {consumer.owner_team} about `{event_type}` validation issues or schema changes.",
                }
            )
    return {
        "event_type": event_type,
        "affected_consumers": affected,
        "affected_teams": sorted({item["owner_team"] for item in affected}),
        "impact_level": "high" if any(item["impact_level"] == "high" for item in affected) else ("medium" if affected else "low"),
    }
