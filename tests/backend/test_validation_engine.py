from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

from event_guardian.contracts.schema_loader import load_schema_file
from event_guardian.validation.engine import ValidationEngine


def lookup_for(path: str):
    schema = load_schema_file(Path(path))
    return SimpleNamespace(version=SimpleNamespace(id="ver_local", schema_json=schema))


def test_valid_event_passes():
    engine = ValidationEngine()
    schema = load_schema_file(Path("examples/events/valid/order_created_valid.json"))
    outcome = engine.validate_contract_payload(lookup_result=lookup_for("examples/contracts/order_created_v1.json"), event_type="order_created", event_version="1.0", payload=schema)
    assert outcome.valid is True
    assert outcome.validation_errors == []


def test_missing_required_field_fails():
    engine = ValidationEngine()
    payload = load_schema_file(Path("examples/events/invalid/order_created_missing_user_id.json"))
    outcome = engine.validate_contract_payload(lookup_result=lookup_for("examples/contracts/order_created_v1.json"), event_type="order_created", event_version="1.0", payload=payload)
    assert outcome.valid is False
    assert outcome.validation_errors[0].error_code == "missing_required_field"


def test_wrong_type_and_enum_fail():
    engine = ValidationEngine()
    payload = load_schema_file(Path("examples/events/invalid/order_created_amount_string.json"))
    outcome = engine.validate_contract_payload(lookup_result=lookup_for("examples/contracts/order_created_v1.json"), event_type="order_created", event_version="1.0", payload=payload)
    assert any(item.error_code == "wrong_type" for item in outcome.validation_errors)

    payload_enum = load_schema_file(Path("examples/events/invalid/order_created_invalid_currency.json"))
    outcome_enum = engine.validate_contract_payload(lookup_result=lookup_for("examples/contracts/order_created_v1.json"), event_type="order_created", event_version="1.0", payload=payload_enum)
    assert any(item.error_code == "invalid_enum_value" for item in outcome_enum.validation_errors)


def test_unknown_event_version_fails():
    engine = ValidationEngine()
    payload = load_schema_file(Path("examples/events/invalid/unknown_event_version.json"))
    lookup = SimpleNamespace(contract=SimpleNamespace(id="ctr_local"), version=None)
    outcome = engine.validate_contract_payload(lookup_result=lookup, event_type="order_created", event_version="9.9", payload=payload)
    assert outcome.valid is False
    assert outcome.validation_errors[0].error_code == "unknown_event_version"


def test_nested_and_array_validation_work():
    engine = ValidationEngine()
    payload = load_schema_file(Path("examples/events/valid/order_created_valid.json"))
    payload["items"][0]["quantity"] = "two"
    outcome = engine.validate_contract_payload(lookup_result=lookup_for("examples/contracts/order_created_v1.json"), event_type="order_created", event_version="1.0", payload=payload)
    assert outcome.valid is False
    assert any("items.0.quantity" in item.field_path for item in outcome.validation_errors)
