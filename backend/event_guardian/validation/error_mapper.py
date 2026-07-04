from __future__ import annotations

from typing import Any

from jsonschema import ValidationError

from event_guardian.validation.models import ValidationIssue

ERROR_CODE_MAP = {
    "required": "missing_required_field",
    "type": "wrong_type",
    "enum": "invalid_enum_value",
    "format": "invalid_string_format",
    "minimum": "numeric_minimum_violation",
    "maximum": "numeric_maximum_violation",
    "minLength": "string_length_violation",
    "maxLength": "string_length_violation",
    "additionalProperties": "unexpected_field",
    "minItems": "array_length_violation",
    "items": "invalid_array_item_type",
}


def _render_path(error: ValidationError) -> str:
    if error.absolute_path:
        return ".".join(str(part) for part in error.absolute_path)
    return "$"


def _expected(error: ValidationError) -> str:
    validator = error.validator
    value = error.validator_value
    if validator == "type":
        return f"type {value}"
    if validator == "required":
        missing_field = str(error.message).split("'")[1]
        return f"field {missing_field} to be present"
    if validator == "enum":
        return f"one of {value}"
    if validator in {"minimum", "maximum", "minLength", "maxLength", "minItems"}:
        return f"{validator} {value}"
    if validator == "format":
        return f"format {value}"
    return str(value)


def _received(error: ValidationError) -> str:
    instance = error.instance
    if instance is None:
        return "null"
    return type(instance).__name__


def _message(error: ValidationError) -> str:
    path = _render_path(error)
    if error.validator == "type":
        return f"Field `{path}` is invalid. Expected {error.validator_value}, but received {error.instance!r}."
    if error.validator == "required":
        missing = str(error.message).split("'")[1]
        return f"Field `{missing}` is required but was not provided in `{path}`."
    if error.validator == "enum":
        return f"Field `{path}` is invalid. Expected one of {error.validator_value}, but received {error.instance!r}."
    return f"Field `{path}` failed validation: {error.message}."


def _suggestion(error: ValidationError) -> str:
    validator = error.validator
    if validator == "type":
        return "Update the producer to emit the field using the expected JSON type."
    if validator == "required":
        return "Add the missing field before emitting the event."
    if validator == "enum":
        return "Use one of the allowed enum values defined by the contract."
    if validator == "format":
        return "Correct the field format to match the contract, such as a valid email or timestamp."
    if validator in {"minimum", "maximum"}:
        return "Adjust the numeric value so it falls within the allowed contract range."
    if validator in {"minLength", "maxLength"}:
        return "Adjust the string length to satisfy the contract constraints."
    return "Correct the payload field to match the registered event contract."


def severity_from_errors(issues: list[ValidationIssue]) -> str:
    if not issues:
        return "info"
    if any(issue.error_code in {"unknown_event_type", "unknown_event_version", "schema_reference_resolution_error"} for issue in issues):
        return "critical"
    if any(issue.error_code in {"missing_required_field", "wrong_type"} for issue in issues):
        return "high"
    return "medium"


def map_error(error: ValidationError) -> ValidationIssue:
    return ValidationIssue(
        field_path=_render_path(error),
        error_code=ERROR_CODE_MAP.get(error.validator, error.validator or "validation_error"),
        expected=_expected(error),
        received=_received(error),
        actual_value=error.instance,
        message=_message(error),
        severity="high" if error.validator in {"required", "type", "enum"} else "medium",
        suggestion=_suggestion(error),
    )


def make_custom_issue(*, field_path: str, error_code: str, expected: str, received: str, actual_value: Any, message: str, severity: str, suggestion: str) -> ValidationIssue:
    return ValidationIssue(
        field_path=field_path,
        error_code=error_code,
        expected=expected,
        received=received,
        actual_value=actual_value,
        message=message,
        severity=severity,
        suggestion=suggestion,
    )
