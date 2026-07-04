from __future__ import annotations

from pathlib import Path

from event_guardian.contracts.compatibility import check_compatibility
from event_guardian.contracts.schema_loader import load_schema_file


def test_added_optional_field_is_safe():
    old_schema = load_schema_file(Path("examples/contracts/order_created_v1.json"))
    new_schema = load_schema_file(Path("examples/contracts/order_created_v1_1.json"))
    result = check_compatibility(old_schema, new_schema)
    assert result.compatibility_status == "compatible"
    assert any("Added optional field `sales_channel`" in item for item in result.safe_changes)


def test_removed_required_field_is_breaking():
    old_schema = load_schema_file(Path("examples/contracts/order_created_v1.json"))
    new_schema = load_schema_file(Path("examples/contracts/order_created_v2_breaking.json"))
    result = check_compatibility(old_schema, new_schema, {"user_id"})
    assert result.compatibility_status == "incompatible"
    assert any("Removed field `user_id`" in item or "known consumers" in item for item in result.breaking_changes)


def test_changed_type_and_removed_enum_are_breaking():
    old_schema = load_schema_file(Path("examples/contracts/payment_completed_v1.json"))
    new_schema = load_schema_file(Path("examples/contracts/payment_completed_v2_breaking.json"))
    result = check_compatibility(old_schema, new_schema)
    assert any("Changed type for `payment_id`" in item for item in result.breaking_changes)
    assert any("Removed enum values" in item for item in result.breaking_changes)
