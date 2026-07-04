from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Sequence

from event_guardian.storage.models import ValidationResult


def group_validation_errors(results: Sequence[ValidationResult]) -> list[dict]:
    counter: Counter[tuple[str, str, str, str]] = Counter()
    for result in results:
        for error in result.validation_errors_json:
            key = (
                error.get("error_code", "unknown"),
                error.get("field_path", "$"),
                result.event_type,
                result.producer,
            )
            counter[key] += 1
    return [
        {
            "error_code": key[0],
            "field_path": key[1],
            "event_type": key[2],
            "producer": key[3],
            "count": count,
        }
        for key, count in counter.most_common(20)
    ]


def detect_anomalies(results: Sequence[ValidationResult], min_event_count: int = 20) -> list[dict]:
    by_producer: dict[str, list[ValidationResult]] = defaultdict(list)
    for result in results:
        by_producer[result.producer].append(result)
    anomalies: list[dict] = []
    for producer, items in by_producer.items():
        if len(items) < min_event_count:
            continue
        invalid = sum(1 for item in items if not item.valid)
        invalid_rate = invalid / len(items)
        unknown_versions = sum(
            1
            for item in items
            if any(err.get("error_code") == "unknown_event_version" for err in item.validation_errors_json)
        )
        if invalid_rate > 0.3:
            anomalies.append({
                "type": "invalid_event_rate_spike",
                "producer": producer,
                "message": f"Producer `{producer}` has an invalid event rate of {invalid_rate:.0%}, above the expected baseline.",
            })
        if unknown_versions >= max(3, len(items) // 4):
            anomalies.append({
                "type": "unknown_event_version_spike",
                "producer": producer,
                "message": f"Producer `{producer}` is emitting many unknown contract versions.",
            })
    return anomalies
