from __future__ import annotations

from types import SimpleNamespace

from event_guardian.consumers.impact import analyze_consumer_impact


def test_affected_consumers_identified():
    consumers = [
        SimpleNamespace(name="analytics-service", owner_team="data", criticality="high", consumed_events_json=[{"event_type": "order_created"}], required_fields_json={"order_created": ["amount", "currency"]}),
        SimpleNamespace(name="notification-service", owner_team="engagement", criticality="medium", consumed_events_json=[{"event_type": "user_registered"}], required_fields_json={"user_registered": ["email"]}),
    ]
    impact = analyze_consumer_impact(consumers, "order_created", {"amount": 100, "currency": "USD"}, {"amount"})
    assert impact["affected_consumers"][0]["consumer"] == "analytics-service"
    assert impact["affected_teams"] == ["data"]
