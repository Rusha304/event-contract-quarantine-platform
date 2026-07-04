from __future__ import annotations

from types import SimpleNamespace

from event_guardian.producers.quality import calculate_quality_snapshot


def make_result(valid: bool, errors: list[dict]):
    return SimpleNamespace(valid=valid, validation_errors_json=errors, created_at=SimpleNamespace(isoformat=lambda: "2026-07-03T00:00:00Z"))


def test_invalid_events_reduce_quality_score():
    healthy = [make_result(True, []) for _ in range(8)]
    broken = healthy + [make_result(False, [{"error_code": "wrong_type", "field_path": "amount", "severity": "high"}]) for _ in range(4)]
    healthy_score = calculate_quality_snapshot("order-service", healthy)["quality_score"]
    broken_score = calculate_quality_snapshot("order-service", broken)["quality_score"]
    assert broken_score < healthy_score


def test_repeated_high_severity_errors_reduce_score_more():
    repeated = [make_result(False, [{"error_code": "unknown_event_version", "field_path": "event_version", "severity": "critical"}]) for _ in range(5)]
    score = calculate_quality_snapshot("order-service", repeated)["quality_score"]
    assert score < 60
