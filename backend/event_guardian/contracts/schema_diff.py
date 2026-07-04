from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class ChangeBucket:
    breaking: list[str] = field(default_factory=list)
    risky: list[str] = field(default_factory=list)
    safe: list[str] = field(default_factory=list)
    informational: list[str] = field(default_factory=list)


@dataclass
class CompatibilityResult:
    compatibility_status: str
    breaking_changes: list[str]
    risky_changes: list[str]
    safe_changes: list[str]
    informational_changes: list[str]
    recommendations: list[str]
    migration_notes: list[str]


def _type_set(schema: dict[str, Any], field: str) -> set[str]:
    raw = schema.get("properties", {}).get(field, {}).get("type")
    if raw is None:
        return set()
    if isinstance(raw, list):
        return set(raw)
    return {str(raw)}


def diff_schemas(old: dict[str, Any], new: dict[str, Any], known_consumer_fields: set[str] | None = None) -> CompatibilityResult:
    known_consumer_fields = known_consumer_fields or set()
    old_props = old.get("properties", {})
    new_props = new.get("properties", {})
    old_required = set(old.get("required", []))
    new_required = set(new.get("required", []))
    bucket = ChangeBucket()

    removed_fields = set(old_props) - set(new_props)
    for field in sorted(removed_fields):
        bucket.breaking.append(f"Removed field `{field}` from the schema.")
        if field in known_consumer_fields:
            bucket.breaking.append(f"Removed field `{field}` that is required by known consumers.")

    added_fields = set(new_props) - set(old_props)
    for field in sorted(added_fields):
        if field in new_required:
            bucket.risky.append(f"Added new required field `{field}` which can break older producers.")
        else:
            bucket.safe.append(f"Added optional field `{field}`.")

    for field in sorted(set(old_props) & set(new_props)):
        old_types = _type_set(old, field)
        new_types = _type_set(new, field)
        if old_types and new_types and old_types != new_types:
            if old_types.issubset(new_types):
                bucket.safe.append(f"Expanded accepted types for `{field}` from {sorted(old_types)} to {sorted(new_types)}.")
            else:
                bucket.breaking.append(f"Changed type for `{field}` from {sorted(old_types)} to {sorted(new_types)}.")

        old_enum = old_props[field].get("enum")
        new_enum = new_props[field].get("enum")
        if old_enum is not None and new_enum is not None:
            old_enum_set = set(old_enum)
            new_enum_set = set(new_enum)
            removed = old_enum_set - new_enum_set
            added = new_enum_set - old_enum_set
            if removed:
                bucket.breaking.append(f"Removed enum values {sorted(removed)} from `{field}`.")
            if added:
                bucket.safe.append(f"Added enum values {sorted(added)} to `{field}`.")

        for constraint in ("minimum", "maximum", "minLength", "maxLength"):
            old_constraint = old_props[field].get(constraint)
            new_constraint = new_props[field].get(constraint)
            if old_constraint is None or new_constraint is None or old_constraint == new_constraint:
                continue
            if constraint in {"minimum", "minLength"}:
                if new_constraint > old_constraint:
                    bucket.breaking.append(f"Narrowed `{field}` with stricter {constraint} from {old_constraint} to {new_constraint}.")
                else:
                    bucket.safe.append(f"Loosened `{field}` {constraint} from {old_constraint} to {new_constraint}.")
            else:
                if new_constraint < old_constraint:
                    bucket.breaking.append(f"Narrowed `{field}` with stricter {constraint} from {old_constraint} to {new_constraint}.")
                else:
                    bucket.safe.append(f"Loosened `{field}` {constraint} from {old_constraint} to {new_constraint}.")

        old_nullable = "null" in _type_set(old, field)
        new_nullable = "null" in _type_set(new, field)
        if old_nullable and not new_nullable:
            bucket.breaking.append(f"Removed nullable support for `{field}`.")
        elif not old_nullable and new_nullable:
            bucket.safe.append(f"Added nullable support for `{field}`.")

        old_items = old_props[field].get("items", {}).get("type")
        new_items = new_props[field].get("items", {}).get("type")
        if old_items and new_items and old_items != new_items:
            bucket.breaking.append(f"Changed array item type for `{field}` from `{old_items}` to `{new_items}`.")

    for field in sorted(old_required - new_required):
        bucket.safe.append(f"Made field `{field}` optional.")
    for field in sorted(new_required - old_required):
        if field in old_props:
            bucket.breaking.append(f"Made previously optional field `{field}` required.")

    if old.get("description") != new.get("description"):
        bucket.informational.append("Updated schema documentation or description.")

    recommendations: list[str] = []
    if bucket.breaking:
        recommendations.append("Treat this version as incompatible and coordinate consumer migration before activation.")
    if bucket.risky:
        recommendations.append("Notify producer teams and validate sample payloads before rollout.")
    if bucket.safe and not bucket.breaking:
        recommendations.append("This change can usually be rolled out without forcing consumers to upgrade immediately.")
    if not recommendations:
        recommendations.append("No significant schema changes were detected.")

    migration_notes = [
        "Re-run example payload validation against the target version.",
        "Review affected consumers before promoting a draft contract to active.",
    ]
    compatibility_status = "compatible"
    if bucket.breaking:
        compatibility_status = "incompatible"
    elif bucket.risky:
        compatibility_status = "risky"

    return CompatibilityResult(
        compatibility_status=compatibility_status,
        breaking_changes=bucket.breaking,
        risky_changes=bucket.risky,
        safe_changes=bucket.safe,
        informational_changes=bucket.informational,
        recommendations=recommendations,
        migration_notes=migration_notes,
    )
