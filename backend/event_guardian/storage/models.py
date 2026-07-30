from __future__ import annotations

from datetime import datetime

from sqlalchemy import JSON, BigInteger, Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

from event_guardian.utils.time import utc_now


class Base(DeclarativeBase):
    pass


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class EventContract(Base, TimestampMixin):
    __tablename__ = "event_contracts"

    id: Mapped[str] = mapped_column(String(50), primary_key=True)
    event_type: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    owner_team: Mapped[str] = mapped_column(String(255))
    description: Mapped[str] = mapped_column(Text, default="")
    compatibility_mode: Mapped[str] = mapped_column(String(50), default="backward")
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now)

    versions: Mapped[list[ContractVersion]] = relationship(back_populates="contract", cascade="all, delete-orphan")


class ContractVersion(Base):
    __tablename__ = "contract_versions"

    id: Mapped[str] = mapped_column(String(50), primary_key=True)
    contract_id: Mapped[str] = mapped_column(ForeignKey("event_contracts.id", ondelete="CASCADE"), index=True)
    version: Mapped[str] = mapped_column(String(50), index=True)
    schema_json: Mapped[dict] = mapped_column(JSON)
    status: Mapped[str] = mapped_column(String(50), default="draft")
    example_valid_payload_json: Mapped[dict] = mapped_column(JSON, default=dict)
    example_invalid_payload_json: Mapped[dict] = mapped_column(JSON, default=dict)
    documentation: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    deprecated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    contract: Mapped[EventContract] = relationship(back_populates="versions")


class Producer(Base, TimestampMixin):
    __tablename__ = "producers"

    id: Mapped[str] = mapped_column(String(50), primary_key=True)
    name: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    owner_team: Mapped[str] = mapped_column(String(255))
    service_tier: Mapped[str] = mapped_column(String(50), default="tier-2")
    description: Mapped[str] = mapped_column(Text, default="")


class Consumer(Base, TimestampMixin):
    __tablename__ = "consumers"

    id: Mapped[str] = mapped_column(String(50), primary_key=True)
    name: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    owner_team: Mapped[str] = mapped_column(String(255))
    criticality: Mapped[str] = mapped_column(String(50), default="medium")
    description: Mapped[str] = mapped_column(Text, default="")
    consumed_events_json: Mapped[list] = mapped_column(JSON, default=list)
    required_fields_json: Mapped[dict] = mapped_column(JSON, default=dict)


class ValidationResult(Base):
    __tablename__ = "validation_results"

    id: Mapped[str] = mapped_column(String(50), primary_key=True)
    event_type: Mapped[str] = mapped_column(String(255), index=True)
    event_version: Mapped[str] = mapped_column(String(50), index=True)
    producer: Mapped[str] = mapped_column(String(255), index=True)
    valid: Mapped[bool] = mapped_column(Boolean, index=True)
    severity: Mapped[str] = mapped_column(String(50), default="info")
    schema_version_id: Mapped[str | None] = mapped_column(String(50), nullable=True)
    validation_errors_json: Mapped[list] = mapped_column(JSON, default=list)
    validation_time_ms: Mapped[float] = mapped_column(Float, default=0.0)
    routed_to: Mapped[str] = mapped_column(String(255), default="")
    redpanda_topic: Mapped[str | None] = mapped_column(String(255), nullable=True)
    sqs_message_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class QuarantinedEvent(Base):
    __tablename__ = "quarantined_events"

    id: Mapped[str] = mapped_column(String(50), primary_key=True)
    validation_result_id: Mapped[str] = mapped_column(ForeignKey("validation_results.id", ondelete="CASCADE"), index=True)
    event_type: Mapped[str] = mapped_column(String(255), index=True)
    event_version: Mapped[str] = mapped_column(String(50), index=True)
    producer: Mapped[str] = mapped_column(String(255), index=True)
    raw_payload_json: Mapped[dict] = mapped_column(JSON)
    corrected_payload_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    validation_errors_json: Mapped[list] = mapped_column(JSON, default=list)
    severity: Mapped[str] = mapped_column(String(50), default="high")
    status: Mapped[str] = mapped_column(String(50), default="open", index=True)
    occurrence_count: Mapped[int] = mapped_column(Integer, default=1)
    first_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    last_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    replayed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    sqs_message_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    redpanda_topic: Mapped[str | None] = mapped_column(String(255), nullable=True)
    kafka_topic: Mapped[str | None] = mapped_column(String(255), nullable=True)
    kafka_partition: Mapped[int | None] = mapped_column(Integer, nullable=True)
    kafka_offset: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    contract_version_id: Mapped[str | None] = mapped_column(String(50), nullable=True)
    notes: Mapped[str] = mapped_column(Text, default="")


class EventLineage(Base):
    __tablename__ = "event_lineage"

    id: Mapped[str] = mapped_column(String(50), primary_key=True)
    event_type: Mapped[str] = mapped_column(String(255), index=True)
    event_version: Mapped[str] = mapped_column(String(50))
    producer: Mapped[str] = mapped_column(String(255), index=True)
    kafka_topic: Mapped[str] = mapped_column(String(255), index=True)
    kafka_partition: Mapped[int] = mapped_column(Integer)
    kafka_offset: Mapped[int] = mapped_column(BigInteger)
    contract_version_id: Mapped[str | None] = mapped_column(String(50), nullable=True)
    validation_result_id: Mapped[str | None] = mapped_column(
        ForeignKey("validation_results.id", ondelete="SET NULL"), nullable=True, index=True,
    )
    quarantined_event_id: Mapped[str | None] = mapped_column(
        ForeignKey("quarantined_events.id", ondelete="SET NULL"), nullable=True, index=True,
    )
    outcome: Mapped[str] = mapped_column(String(50), index=True)
    routed_to: Mapped[str] = mapped_column(String(255), default="")
    raw_payload_json: Mapped[dict] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class ReplayJob(Base, TimestampMixin):
    __tablename__ = "replay_jobs"

    id: Mapped[str] = mapped_column(String(50), primary_key=True)
    quarantine_id: Mapped[str] = mapped_column(ForeignKey("quarantined_events.id", ondelete="CASCADE"), index=True)
    status: Mapped[str] = mapped_column(String(50), default="pending")
    corrected_payload_json: Mapped[dict] = mapped_column(JSON, default=dict)
    replay_topic: Mapped[str] = mapped_column(String(255), default="events.replay")
    replayed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)


class AuditLog(Base, TimestampMixin):
    __tablename__ = "audit_logs"

    id: Mapped[str] = mapped_column(String(50), primary_key=True)
    actor: Mapped[str] = mapped_column(String(255), default="system")
    action: Mapped[str] = mapped_column(String(255))
    resource_type: Mapped[str] = mapped_column(String(255))
    resource_id: Mapped[str] = mapped_column(String(50), index=True)
    before_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    after_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)


class Report(Base):
    __tablename__ = "reports"

    id: Mapped[str] = mapped_column(String(50), primary_key=True)
    report_type: Mapped[str] = mapped_column(String(255), index=True)
    title: Mapped[str] = mapped_column(String(255))
    format: Mapped[str] = mapped_column(String(20), default="json")
    local_path: Mapped[str] = mapped_column(Text)
    s3_bucket: Mapped[str | None] = mapped_column(String(255), nullable=True)
    s3_key: Mapped[str | None] = mapped_column(Text, nullable=True)
    generated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    metadata_json: Mapped[dict] = mapped_column(JSON, default=dict)


class ProducerQualitySnapshot(Base):
    __tablename__ = "producer_quality_snapshots"

    id: Mapped[str] = mapped_column(String(50), primary_key=True)
    producer: Mapped[str] = mapped_column(String(255), index=True)
    total_events: Mapped[int] = mapped_column(Integer, default=0)
    valid_events: Mapped[int] = mapped_column(Integer, default=0)
    invalid_events: Mapped[int] = mapped_column(Integer, default=0)
    quality_score: Mapped[float] = mapped_column(Float, default=100.0)
    top_errors_json: Mapped[list] = mapped_column(JSON, default=list)
    snapshot_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
