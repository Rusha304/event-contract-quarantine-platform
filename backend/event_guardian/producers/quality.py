from __future__ import annotations

from collections import Counter
from collections.abc import Sequence

from event_guardian.storage.models import ProducerQualitySnapshot, ValidationResult


def calculate_quality_snapshot(producer: str, results: Sequence[ValidationResult]) -> dict:
    total = len(results)
    valid = sum(1 for item in results if item.valid)
    invalid = total - valid
    invalid_rate = invalid / total if total else 0.0
    repeated_error_penalty = 0
    top_errors_counter: Counter[str] = Counter()
    severity_penalty = 0.0
    for result in results:
        if result.valid:
            continue
        for error in result.validation_errors_json:
            key = f"{error.get('error_code')}::{error.get('field_path')}"
            top_errors_counter[key] += 1
            if error.get("severity") == "critical":
                severity_penalty += 10
            elif error.get("severity") == "high":
                severity_penalty += 5
            else:
                severity_penalty += 2
    repeated_error_penalty = sum(max(count - 2, 0) for count in top_errors_counter.values())
    unknown_penalty = sum(
        8 for result in results if any(err.get("error_code") in {"unknown_event_type", "unknown_event_version"} for err in result.validation_errors_json)
    )
    recovery_bonus = min(valid * 0.5, 10)
    score = max(0.0, min(100.0, 100 - (invalid_rate * 60) - severity_penalty - repeated_error_penalty - unknown_penalty + recovery_bonus))
    top_errors = [{"error": key, "count": count} for key, count in top_errors_counter.most_common(5)]
    return {
        "producer": producer,
        "total_events": total,
        "valid_events": valid,
        "invalid_events": invalid,
        "validation_success_rate": round((valid / total) * 100, 2) if total else 100.0,
        "invalid_event_rate": round(invalid_rate * 100, 2),
        "quality_score": round(score, 2),
        "top_errors_json": top_errors,
        "top_error_types": top_errors,
        "most_recent_failure": next((result.created_at.isoformat() for result in results if not result.valid), None),
    }


def snapshot_to_response(snapshot: ProducerQualitySnapshot) -> dict:
    return {
        "producer": snapshot.producer,
        "total_events": snapshot.total_events,
        "valid_events": snapshot.valid_events,
        "invalid_events": snapshot.invalid_events,
        "quality_score": snapshot.quality_score,
        "top_errors": snapshot.top_errors_json,
        "snapshot_at": snapshot.snapshot_at.isoformat(),
    }
