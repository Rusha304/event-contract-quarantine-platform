from __future__ import annotations

from pydantic import BaseModel, Field


class ValidationIssue(BaseModel):
    field_path: str
    error_code: str
    expected: str
    received: str
    actual_value: object | None = None
    message: str
    severity: str = "high"
    suggestion: str


class ValidationOutcome(BaseModel):
    valid: bool
    event_type: str
    event_version: str
    schema_version_id: str | None = None
    validation_errors: list[ValidationIssue] = Field(default_factory=list)
    severity: str = "info"
    routed_to: str = ""
    redpanda_topic: str | None = None
    validation_time_ms: float = 0.0
