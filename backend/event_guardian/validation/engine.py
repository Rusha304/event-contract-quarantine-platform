from __future__ import annotations

from time import perf_counter
from typing import Any

from jsonschema import Draft202012Validator, FormatChecker, exceptions

from event_guardian.streaming.topics import quarantine_topic_name, valid_topic_name
from event_guardian.validation.error_mapper import (
    make_custom_issue,
    map_error,
    severity_from_errors,
)
from event_guardian.validation.models import ValidationIssue, ValidationOutcome


class ValidationEngine:
    def __init__(self) -> None:
        self.format_checker = FormatChecker()

    def validate_contract_payload(
        self,
        *,
        lookup_result: Any | None,
        event_type: str,
        event_version: str,
        payload: dict[str, Any],
    ) -> ValidationOutcome:
        started = perf_counter()
        issues: list[ValidationIssue] = []
        schema_version_id: str | None = None
        if lookup_result is None:
            issues.append(
                make_custom_issue(
                    field_path="$",
                    error_code="unknown_event_type",
                    expected="registered event_type",
                    received=event_type,
                    actual_value=payload,
                    message=f"Event type `{event_type}` does not have a registered contract.",
                    severity="critical",
                    suggestion="Register the contract before emitting this event type.",
                )
            )
        elif lookup_result.version is None:
            issues.append(
                make_custom_issue(
                    field_path="event_version",
                    error_code="unknown_event_version",
                    expected="known contract version",
                    received=event_version,
                    actual_value=event_version,
                    message=f"Event version `{event_version}` is not registered for `{event_type}`.",
                    severity="critical",
                    suggestion="Use an active contract version or register the new version first.",
                )
            )
        else:
            schema_version_id = lookup_result.version.id
            try:
                validator = Draft202012Validator(
                    lookup_result.version.schema_json,
                    format_checker=self.format_checker,
                )
                issues = [map_error(error) for error in validator.iter_errors(payload)]
            except exceptions._WrappedReferencingError as exc:
                issues = [
                    make_custom_issue(
                        field_path="$",
                        error_code="schema_reference_resolution_error",
                        expected="resolvable schema references",
                        received="unresolved reference",
                        actual_value=str(exc),
                        message=f"The schema for `{event_type}` version `{event_version}` contains an unresolved reference.",
                        severity="critical",
                        suggestion="Fix the contract schema references before using this version.",
                    )
                ]
            except exceptions._RefResolutionError as exc:
                issues = [
                    make_custom_issue(
                        field_path="$",
                        error_code="schema_reference_resolution_error",
                        expected="resolvable schema references",
                        received="unresolved reference",
                        actual_value=str(exc),
                        message=f"The schema for `{event_type}` version `{event_version}` contains an unresolved reference.",
                        severity="critical",
                        suggestion="Fix the contract schema references before using this version.",
                    )
                ]
        duration_ms = round((perf_counter() - started) * 1000, 3)
        severity = severity_from_errors(issues)
        valid = not issues
        return ValidationOutcome(
            valid=valid,
            event_type=event_type,
            event_version=event_version,
            schema_version_id=schema_version_id,
            validation_errors=issues,
            severity="info" if valid else severity,
            routed_to=valid_topic_name(event_type) if valid else quarantine_topic_name(),
            redpanda_topic=valid_topic_name(event_type) if valid else quarantine_topic_name(),
            validation_time_ms=duration_ms,
        )
