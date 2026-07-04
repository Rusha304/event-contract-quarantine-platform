from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


class ContractVersionPayload(BaseModel):
    version: str
    schema_body: dict[str, Any] = Field(alias="schema_json")
    status: Literal["active", "deprecated", "blocked", "draft"] = "draft"
    example_valid_payload_json: dict[str, Any] = Field(default_factory=dict)
    example_invalid_payload_json: dict[str, Any] = Field(default_factory=dict)
    documentation: str = ""


class ContractCreatePayload(ContractVersionPayload):
    event_type: str
    owner_team: str
    description: str = ""
    compatibility_mode: str = "backward"


class CompatibilityCheckPayload(BaseModel):
    old_version: str
    new_schema: dict[str, Any]
    known_consumer_fields: list[str] = Field(default_factory=list)


class ValidateExamplePayload(BaseModel):
    payload: dict[str, Any]


class EventIngestPayload(BaseModel):
    producer: str
    event_type: str
    event_version: str
    payload: dict[str, Any]


class EventBatchPayload(BaseModel):
    events: list[EventIngestPayload]


class QuarantineStatusPayload(BaseModel):
    status: Literal["open", "investigating", "fixed", "replayed", "ignored"]
    notes: str = ""


class CorrectedPayloadRequest(BaseModel):
    payload: dict[str, Any]


class ImpactAnalyzePayload(BaseModel):
    event_type: str
    payload: dict[str, Any]
    changed_fields: list[str] = Field(default_factory=list)


class ReportGeneratePayload(BaseModel):
    type: str
    format: Literal["json", "markdown", "html"] = "json"
