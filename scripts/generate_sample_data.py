from __future__ import annotations

import json
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]


def write_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2))


def write_yaml(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump(payload, sort_keys=False))


def schema_base(event_type: str, version: str, owner_team: str, description: str, properties: dict, required: list[str], valid_example: dict, invalid_example: dict, status: str = "active") -> dict:
    return {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "type": "object",
        "description": description,
        "x-event-type": event_type,
        "x-version": version,
        "x-owner-team": owner_team,
        "x-compatibility-mode": "backward",
        "x-status": status,
        "x-documentation": f"Contract for {event_type} version {version}.",
        "x-example-valid-payload": valid_example,
        "x-example-invalid-payload": invalid_example,
        "properties": properties,
        "required": required,
        "additionalProperties": False,
    }


def main() -> None:
    contracts = ROOT / "examples/contracts"
    valid_events = ROOT / "examples/events/valid"
    invalid_events = ROOT / "examples/events/invalid"
    consumers_dir = ROOT / "examples/consumers"
    producers_dir = ROOT / "examples/producers"
    scenarios_dir = ROOT / "examples/scenarios"
    reports_dir = ROOT / "examples/reports"

    order_valid = {
        "event_type": "order_created",
        "event_version": "1.0",
        "order_id": "ord_123",
        "user_id": "user_456",
        "amount": 149.99,
        "currency": "USD",
        "created_at": "2026-07-03T12:00:00Z",
        "items": [{"sku": "sku_1", "quantity": 2}],
    }
    order_invalid_amount = {**order_valid, "amount": "149.99 dollars"}
    order_missing_user = {k: v for k, v in order_valid.items() if k != "user_id"}
    order_invalid_currency = {**order_valid, "currency": "US Dollars"}

    write_json(contracts / "order_created_v1.json", schema_base(
        "order_created", "1.0", "orders", "Order creation event.",
        {
            "event_type": {"type": "string", "const": "order_created"},
            "event_version": {"type": "string", "const": "1.0"},
            "order_id": {"type": "string", "minLength": 5},
            "user_id": {"type": "string", "minLength": 5},
            "amount": {"type": "number", "minimum": 0},
            "currency": {"type": "string", "enum": ["USD", "EUR", "GBP"]},
            "created_at": {"type": "string", "format": "date-time"},
            "items": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "sku": {"type": "string"},
                        "quantity": {"type": "integer", "minimum": 1},
                    },
                    "required": ["sku", "quantity"],
                    "additionalProperties": False,
                },
            },
        },
        ["event_type", "event_version", "order_id", "user_id", "amount", "currency", "created_at", "items"],
        order_valid,
        order_invalid_amount,
    ))

    write_json(contracts / "order_created_v1_1.json", schema_base(
        "order_created", "1.1", "orders", "Order creation event with optional sales channel.",
        {
            "event_type": {"type": "string", "const": "order_created"},
            "event_version": {"type": "string", "const": "1.1"},
            "order_id": {"type": "string", "minLength": 5},
            "user_id": {"type": "string", "minLength": 5},
            "amount": {"type": "number", "minimum": 0},
            "currency": {"type": "string", "enum": ["USD", "EUR", "GBP", "CAD"]},
            "created_at": {"type": "string", "format": "date-time"},
            "sales_channel": {"type": "string"},
            "items": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "sku": {"type": "string"},
                        "quantity": {"type": "integer", "minimum": 1},
                    },
                    "required": ["sku", "quantity"],
                    "additionalProperties": False,
                },
            },
        },
        ["event_type", "event_version", "order_id", "user_id", "amount", "currency", "created_at", "items"],
        {**order_valid, "event_version": "1.1", "sales_channel": "web"},
        order_invalid_amount,
    ))

    write_json(contracts / "order_created_v2_breaking.json", schema_base(
        "order_created", "2.0", "orders", "Breaking order schema.",
        {
            "event_type": {"type": "string", "const": "order_created"},
            "event_version": {"type": "string", "const": "2.0"},
            "order_id": {"type": "string", "minLength": 12},
            "customer_id": {"type": "string"},
            "amount": {"type": "string"},
            "currency": {"type": "string", "enum": ["USD", "EUR"]},
            "created_at": {"type": "string", "format": "date-time"},
        },
        ["event_type", "event_version", "order_id", "customer_id", "amount", "currency", "created_at"],
        {
            "event_type": "order_created",
            "event_version": "2.0",
            "order_id": "ord_1234567890",
            "customer_id": "cust_123",
            "amount": "149.99",
            "currency": "USD",
            "created_at": "2026-07-03T12:00:00Z",
        },
        order_invalid_amount,
    ))

    payment_valid = {
        "event_type": "payment_completed",
        "event_version": "1.0",
        "payment_id": "pay_123",
        "order_id": "ord_123",
        "status": "completed",
        "amount": 149.99,
        "currency": "USD",
        "processed_at": "2026-07-03T12:01:00Z",
    }
    write_json(contracts / "payment_completed_v1.json", schema_base(
        "payment_completed", "1.0", "payments", "Payment completion event.",
        {
            "event_type": {"type": "string", "const": "payment_completed"},
            "event_version": {"type": "string", "const": "1.0"},
            "payment_id": {"type": "string"},
            "order_id": {"type": "string"},
            "status": {"type": "string", "enum": ["completed", "settled"]},
            "amount": {"type": "number", "minimum": 0},
            "currency": {"type": "string", "enum": ["USD", "EUR"]},
            "processed_at": {"type": "string", "format": "date-time"},
        },
        ["event_type", "event_version", "payment_id", "order_id", "status", "amount", "currency", "processed_at"],
        payment_valid,
        {**payment_valid, "status": "done"},
    ))
    write_json(contracts / "payment_completed_v2_breaking.json", schema_base(
        "payment_completed", "2.0", "payments", "Breaking payment completion event.",
        {
            "event_type": {"type": "string", "const": "payment_completed"},
            "event_version": {"type": "string", "const": "2.0"},
            "payment_id": {"type": "integer"},
            "order_id": {"type": "string"},
            "status": {"type": "string", "enum": ["settled"]},
            "amount": {"type": "number", "minimum": 10},
            "currency": {"type": "string", "enum": ["USD"]},
            "processed_at": {"type": "string", "format": "date-time"},
        },
        ["event_type", "event_version", "payment_id", "order_id", "status", "amount", "currency", "processed_at"],
        {**payment_valid, "event_version": "2.0", "payment_id": 123},
        {**payment_valid, "status": "done"},
    ))

    user_valid = {
        "event_type": "user_registered",
        "event_version": "1.0",
        "user_id": "user_123",
        "email": "user@example.com",
        "country": "US",
        "registered_at": "2026-07-03T12:05:00Z",
    }
    write_json(contracts / "user_registered_v1.json", schema_base(
        "user_registered", "1.0", "identity", "User registered event.",
        {
            "event_type": {"type": "string", "const": "user_registered"},
            "event_version": {"type": "string", "const": "1.0"},
            "user_id": {"type": "string"},
            "email": {"type": "string", "format": "email"},
            "country": {"type": "string", "minLength": 2, "maxLength": 2},
            "registered_at": {"type": "string", "format": "date-time"},
        },
        ["event_type", "event_version", "user_id", "email", "country", "registered_at"],
        user_valid,
        {**user_valid, "email": "not-an-email"},
    ))
    write_json(contracts / "user_registered_v2_safe.json", schema_base(
        "user_registered", "2.0", "identity", "User registered event with optional marketing preference.",
        {
            "event_type": {"type": "string", "const": "user_registered"},
            "event_version": {"type": "string", "const": "2.0"},
            "user_id": {"type": "string"},
            "email": {"type": "string", "format": "email"},
            "country": {"type": "string", "minLength": 2, "maxLength": 2},
            "marketing_opt_in": {"type": "boolean"},
            "registered_at": {"type": "string", "format": "date-time"},
        },
        ["event_type", "event_version", "user_id", "email", "country", "registered_at"],
        {**user_valid, "event_version": "2.0", "marketing_opt_in": True},
        {**user_valid, "email": "not-an-email"},
    ))

    inventory_valid = {
        "event_type": "inventory_reserved",
        "event_version": "1.0",
        "reservation_id": "res_123",
        "order_id": "ord_123",
        "sku": "sku_1",
        "quantity": 2,
        "reserved_at": "2026-07-03T12:03:00Z",
    }
    write_json(contracts / "inventory_reserved_v1.json", schema_base(
        "inventory_reserved", "1.0", "inventory", "Inventory reservation event.",
        {
            "event_type": {"type": "string", "const": "inventory_reserved"},
            "event_version": {"type": "string", "const": "1.0"},
            "reservation_id": {"type": "string"},
            "order_id": {"type": "string"},
            "sku": {"type": "string"},
            "quantity": {"type": "integer", "minimum": 1},
            "reserved_at": {"type": "string", "format": "date-time"},
        },
        ["event_type", "event_version", "reservation_id", "order_id", "sku", "quantity", "reserved_at"],
        inventory_valid,
        {k: v for k, v in inventory_valid.items() if k != "sku"},
    ))

    refund_valid = {
        "event_type": "refund_issued",
        "event_version": "1.0",
        "refund_id": "ref_123",
        "payment_id": "pay_123",
        "amount": 49.99,
        "currency": "USD",
        "issued_at": "2026-07-03T12:08:00Z",
    }
    write_json(contracts / "refund_issued_v1.json", schema_base(
        "refund_issued", "1.0", "payments", "Refund issued event.",
        {
            "event_type": {"type": "string", "const": "refund_issued"},
            "event_version": {"type": "string", "const": "1.0"},
            "refund_id": {"type": "string"},
            "payment_id": {"type": "string"},
            "amount": {"type": "number", "minimum": 0},
            "currency": {"type": "string", "enum": ["USD", "EUR"]},
            "issued_at": {"type": "string", "format": "date-time"},
        },
        ["event_type", "event_version", "refund_id", "payment_id", "amount", "currency", "issued_at"],
        refund_valid,
        {**refund_valid, "amount": -10},
    ))

    write_json(valid_events / "order_created_valid.json", order_valid)
    write_json(valid_events / "payment_completed_valid.json", payment_valid)
    write_json(valid_events / "user_registered_valid.json", user_valid)
    write_json(valid_events / "inventory_reserved_valid.json", inventory_valid)

    write_json(invalid_events / "order_created_missing_user_id.json", order_missing_user)
    write_json(invalid_events / "order_created_amount_string.json", order_invalid_amount)
    write_json(invalid_events / "order_created_invalid_currency.json", order_invalid_currency)
    write_json(invalid_events / "payment_completed_invalid_status.json", {**payment_valid, "status": "done"})
    write_json(invalid_events / "payment_completed_amount_negative.json", {**payment_valid, "amount": -9.99})
    write_json(invalid_events / "user_registered_invalid_email.json", {**user_valid, "email": "not-an-email"})
    write_json(invalid_events / "inventory_reserved_missing_sku.json", {k: v for k, v in inventory_valid.items() if k != "sku"})
    write_json(invalid_events / "unknown_event_version.json", {**order_valid, "event_version": "9.9"})

    producers: dict[str, dict] = {
        "order_service.yaml": {"name": "order-service", "owner_team": "orders", "service_tier": "tier-1", "description": "Produces order lifecycle events."},
        "payment_service.yaml": {"name": "payment-service", "owner_team": "payments", "service_tier": "tier-1", "description": "Produces payment settlement events."},
        "user_service.yaml": {"name": "user-service", "owner_team": "identity", "service_tier": "tier-1", "description": "Produces user identity events."},
        "inventory_service.yaml": {"name": "inventory-service", "owner_team": "inventory", "service_tier": "tier-1", "description": "Produces inventory reservation events."},
        "refund_service.yaml": {"name": "refund-service", "owner_team": "payments", "service_tier": "tier-2", "description": "Produces refund events."},
    }
    for filename, payload in producers.items():
        write_yaml(producers_dir / filename, payload)

    consumers: dict[str, dict] = {
        "analytics_service.yaml": {
            "name": "analytics-service", "owner_team": "data-platform", "criticality": "high", "description": "Builds dashboards.",
            "consumed_events": [{"event_type": "order_created"}, {"event_type": "payment_completed"}, {"event_type": "user_registered"}],
            "required_fields": {"order_created": ["order_id", "amount", "currency"], "payment_completed": ["payment_id", "status"], "user_registered": ["user_id", "email"]},
        },
        "fraud_risk_service.yaml": {
            "name": "fraud-risk-service", "owner_team": "risk", "criticality": "critical", "description": "Scores risky orders.",
            "consumed_events": [{"event_type": "order_created"}, {"event_type": "payment_completed"}],
            "required_fields": {"order_created": ["user_id", "amount"], "payment_completed": ["payment_id", "amount", "status"]},
        },
        "finance_reporting_service.yaml": {
            "name": "finance-reporting-service", "owner_team": "finance", "criticality": "critical", "description": "Builds finance reports.",
            "consumed_events": [{"event_type": "payment_completed"}, {"event_type": "refund_issued"}],
            "required_fields": {"payment_completed": ["amount", "currency"], "refund_issued": ["amount", "currency"]},
        },
        "notification_service.yaml": {
            "name": "notification-service", "owner_team": "engagement", "criticality": "medium", "description": "Sends notifications.",
            "consumed_events": [{"event_type": "user_registered"}, {"event_type": "order_created"}],
            "required_fields": {"user_registered": ["email"], "order_created": ["order_id", "user_id"]},
        },
        "warehouse_service.yaml": {
            "name": "warehouse-service", "owner_team": "operations", "criticality": "high", "description": "Coordinates warehouse tasks.",
            "consumed_events": [{"event_type": "inventory_reserved"}, {"event_type": "order_created"}],
            "required_fields": {"inventory_reserved": ["sku", "quantity"], "order_created": ["order_id", "items"]},
        },
        "ml_feature_pipeline.yaml": {
            "name": "ML-feature-pipeline", "owner_team": "ml-platform", "criticality": "high", "description": "Builds ML features.",
            "consumed_events": [{"event_type": "order_created"}, {"event_type": "payment_completed"}, {"event_type": "user_registered"}],
            "required_fields": {"order_created": ["user_id", "amount", "currency"], "payment_completed": ["amount", "status"], "user_registered": ["email", "country"]},
        },
    }
    for filename, payload in consumers.items():
        write_yaml(consumers_dir / filename, payload)

    scenarios: dict[str, dict] = {
        "healthy_day.yaml": {"events": [
            {"producer": "order-service", "file": "examples/events/valid/order_created_valid.json"},
            {"producer": "payment-service", "file": "examples/events/valid/payment_completed_valid.json"},
            {"producer": "user-service", "file": "examples/events/valid/user_registered_valid.json"},
        ]},
        "bad_order_deployment.yaml": {"events": [
            {"producer": "order-service", "file": "examples/events/invalid/order_created_amount_string.json"},
            {"producer": "order-service", "file": "examples/events/invalid/order_created_missing_user_id.json"},
        ]},
        "payment_schema_break.yaml": {"events": [
            {"producer": "payment-service", "file": "examples/events/invalid/payment_completed_invalid_status.json"},
            {"producer": "payment-service", "file": "examples/events/invalid/payment_completed_amount_negative.json"},
        ]},
        "unknown_event_version_spike.yaml": {"events": [
            {"producer": "order-service", "file": "examples/events/invalid/unknown_event_version.json"},
            {"producer": "order-service", "file": "examples/events/invalid/unknown_event_version.json"},
            {"producer": "order-service", "file": "examples/events/invalid/unknown_event_version.json"},
        ]},
        "replay_recovery.yaml": {"events": [
            {"producer": "inventory-service", "file": "examples/events/invalid/inventory_reserved_missing_sku.json"},
            {"producer": "inventory-service", "file": "examples/events/valid/inventory_reserved_valid.json"},
        ]},
    }
    for filename, payload in scenarios.items():
        write_yaml(scenarios_dir / filename, payload)

    (reports_dir / "quarantine_summary_example.md").write_text(
        "# Quarantine Summary Report\n\n"
        "Generated at: 2026-07-04T00:54:20Z\n\n"
        "## Summary\n\n"
        "- Total quarantined events: 5\n"
        "- Highest-risk producer: `order-service`\n"
        "- Most common failure: `wrong_type` on `amount`\n"
        "- Top affected teams: `data-platform`, `ml-platform`, `risk`, `operations`\n"
    )
    (reports_dir / "quarantine_summary_example.html").write_text(
        "<!doctype html><html lang='en'><head><meta charset='utf-8' />"
        "<title>Quarantine Summary Report</title></head><body>"
        "<h1>Quarantine Summary Report</h1>"
        "<p>Generated at: 2026-07-04T00:54:20Z</p>"
        "<ul><li>Total quarantined events: 5</li>"
        "<li>Highest-risk producer: <code>order-service</code></li>"
        "<li>Most common failure: <code>wrong_type</code> on <code>amount</code></li></ul>"
        "</body></html>"
    )
    (reports_dir / "quarantine_summary_example.json").write_text(
        json.dumps(
            {
                "title": "Quarantine Summary Report",
                "generated_at": "2026-07-04T00:54:20Z",
                "summary": {
                    "total_quarantined_events": 5,
                    "highest_risk_producer": "order-service",
                    "most_common_failure": "wrong_type on amount",
                },
                "recommended_actions": [
                    "Fix producer serialization for order_created.amount.",
                    "Replay corrected quarantined events only after revalidation passes.",
                    "Notify affected downstream teams before activating breaking schema changes.",
                ],
            },
            indent=2,
        )
    )
    (reports_dir / "producer_quality_example.md").write_text(
        "# Producer Quality Report\n\n"
        "Generated at: 2026-07-04T00:54:20Z\n\n"
        "## Score Snapshot\n\n"
        "- `payment-service`: 100.0\n"
        "- `refund-service`: 100.0\n"
        "- `user-service`: 100.0\n"
        "- `order-service`: 50.0\n"
        "- `inventory-service`: 35.0\n"
    )
    (reports_dir / "schema_compatibility_example.md").write_text(
        "# Schema Compatibility Report\n\n"
        "Generated at: 2026-07-04T00:54:20Z\n\n"
        "## Comparison\n\n"
        "- Event type: `order_created`\n"
        "- Old version: `1.0`\n"
        "- Candidate version: `2.0`\n"
        "- Compatibility status: `incompatible`\n"
    )
    (reports_dir / "aws_integration_health_example.md").write_text(
        "# AWS Integration Health Report\n\n"
        "Generated at: 2026-07-04T00:54:20Z\n\n"
        "## LocalStack Services\n\n"
        "- S3 bucket: `event-contract-guardian-reports-local`\n"
        "- SQS quarantine queue: healthy\n"
        "- SQS replay queue: healthy\n"
        "- CloudWatch-compatible metrics: healthy\n"
    )
    (reports_dir / "validation_summary_example.md").write_text(
        "# Validation Summary Report\n\n"
        "Generated at: 2026-07-04T00:54:20Z\n\n"
        "## Summary\n\n"
        "- Total events processed: 10\n"
        "- Valid events: 5\n"
        "- Invalid events: 5\n"
        "- Validation success rate: 50.0%\n"
    )
    (reports_dir / "replay_audit_example.md").write_text(
        "# Replay Audit Report\n\n"
        "Generated at: 2026-07-04T00:54:20Z\n\n"
        "## Replay Activity\n\n"
        "- Replay candidate: quarantined `order_created` event\n"
        "- Correction applied: `amount` converted from string to number\n"
        "- Revalidation result: passed\n"
        "- Replay target: `events.valid.order_created`\n"
    )


if __name__ == "__main__":
    main()
