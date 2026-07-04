from __future__ import annotations

from event_guardian.contracts.schema_diff import CompatibilityResult, diff_schemas


def check_compatibility(old_schema: dict, new_schema: dict, known_consumer_fields: set[str] | None = None) -> CompatibilityResult:
    return diff_schemas(old_schema, new_schema, known_consumer_fields)
