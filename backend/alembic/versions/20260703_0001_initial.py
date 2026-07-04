from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "20260703_0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "event_contracts",
        sa.Column("id", sa.String(length=50), primary_key=True),
        sa.Column("event_type", sa.String(length=255), nullable=False),
        sa.Column("owner_team", sa.String(length=255), nullable=False),
        sa.Column("description", sa.Text(), nullable=False, server_default=""),
        sa.Column("compatibility_mode", sa.String(length=50), nullable=False, server_default="backward"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_event_contracts_event_type", "event_contracts", ["event_type"], unique=True)

    op.create_table(
        "contract_versions",
        sa.Column("id", sa.String(length=50), primary_key=True),
        sa.Column("contract_id", sa.String(length=50), sa.ForeignKey("event_contracts.id", ondelete="CASCADE"), nullable=False),
        sa.Column("version", sa.String(length=50), nullable=False),
        sa.Column("schema_json", sa.JSON(), nullable=False),
        sa.Column("status", sa.String(length=50), nullable=False, server_default="draft"),
        sa.Column("example_valid_payload_json", sa.JSON(), nullable=False),
        sa.Column("example_invalid_payload_json", sa.JSON(), nullable=False),
        sa.Column("documentation", sa.Text(), nullable=False, server_default=""),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("deprecated_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_contract_versions_contract_id", "contract_versions", ["contract_id"], unique=False)
    op.create_index("ix_contract_versions_version", "contract_versions", ["version"], unique=False)

    op.create_table(
        "producers",
        sa.Column("id", sa.String(length=50), primary_key=True),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("owner_team", sa.String(length=255), nullable=False),
        sa.Column("service_tier", sa.String(length=50), nullable=False, server_default="tier-2"),
        sa.Column("description", sa.Text(), nullable=False, server_default=""),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_producers_name", "producers", ["name"], unique=True)

    op.create_table(
        "consumers",
        sa.Column("id", sa.String(length=50), primary_key=True),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("owner_team", sa.String(length=255), nullable=False),
        sa.Column("criticality", sa.String(length=50), nullable=False, server_default="medium"),
        sa.Column("description", sa.Text(), nullable=False, server_default=""),
        sa.Column("consumed_events_json", sa.JSON(), nullable=False),
        sa.Column("required_fields_json", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_consumers_name", "consumers", ["name"], unique=True)

    op.create_table(
        "validation_results",
        sa.Column("id", sa.String(length=50), primary_key=True),
        sa.Column("event_type", sa.String(length=255), nullable=False),
        sa.Column("event_version", sa.String(length=50), nullable=False),
        sa.Column("producer", sa.String(length=255), nullable=False),
        sa.Column("valid", sa.Boolean(), nullable=False),
        sa.Column("severity", sa.String(length=50), nullable=False, server_default="info"),
        sa.Column("schema_version_id", sa.String(length=50), nullable=True),
        sa.Column("validation_errors_json", sa.JSON(), nullable=False),
        sa.Column("validation_time_ms", sa.Float(), nullable=False),
        sa.Column("routed_to", sa.String(length=255), nullable=False),
        sa.Column("redpanda_topic", sa.String(length=255), nullable=True),
        sa.Column("sqs_message_id", sa.String(length=255), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    for name in ["event_type", "event_version", "producer", "valid"]:
        op.create_index(f"ix_validation_results_{name}", "validation_results", [name], unique=False)

    op.create_table(
        "quarantined_events",
        sa.Column("id", sa.String(length=50), primary_key=True),
        sa.Column("validation_result_id", sa.String(length=50), sa.ForeignKey("validation_results.id", ondelete="CASCADE"), nullable=False),
        sa.Column("event_type", sa.String(length=255), nullable=False),
        sa.Column("event_version", sa.String(length=50), nullable=False),
        sa.Column("producer", sa.String(length=255), nullable=False),
        sa.Column("raw_payload_json", sa.JSON(), nullable=False),
        sa.Column("corrected_payload_json", sa.JSON(), nullable=True),
        sa.Column("validation_errors_json", sa.JSON(), nullable=False),
        sa.Column("severity", sa.String(length=50), nullable=False, server_default="high"),
        sa.Column("status", sa.String(length=50), nullable=False, server_default="open"),
        sa.Column("occurrence_count", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("first_seen_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("replayed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("sqs_message_id", sa.String(length=255), nullable=True),
        sa.Column("redpanda_topic", sa.String(length=255), nullable=True),
        sa.Column("notes", sa.Text(), nullable=False, server_default=""),
    )
    for name in ["validation_result_id", "event_type", "event_version", "producer", "status"]:
        op.create_index(f"ix_quarantined_events_{name}", "quarantined_events", [name], unique=False)

    op.create_table(
        "replay_jobs",
        sa.Column("id", sa.String(length=50), primary_key=True),
        sa.Column("quarantine_id", sa.String(length=50), sa.ForeignKey("quarantined_events.id", ondelete="CASCADE"), nullable=False),
        sa.Column("status", sa.String(length=50), nullable=False, server_default="pending"),
        sa.Column("corrected_payload_json", sa.JSON(), nullable=False),
        sa.Column("replay_topic", sa.String(length=255), nullable=False, server_default="events.replay"),
        sa.Column("replayed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_replay_jobs_quarantine_id", "replay_jobs", ["quarantine_id"], unique=False)

    op.create_table(
        "audit_logs",
        sa.Column("id", sa.String(length=50), primary_key=True),
        sa.Column("actor", sa.String(length=255), nullable=False, server_default="system"),
        sa.Column("action", sa.String(length=255), nullable=False),
        sa.Column("resource_type", sa.String(length=255), nullable=False),
        sa.Column("resource_id", sa.String(length=50), nullable=False),
        sa.Column("before_json", sa.JSON(), nullable=True),
        sa.Column("after_json", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_audit_logs_resource_id", "audit_logs", ["resource_id"], unique=False)

    op.create_table(
        "reports",
        sa.Column("id", sa.String(length=50), primary_key=True),
        sa.Column("report_type", sa.String(length=255), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("format", sa.String(length=20), nullable=False, server_default="json"),
        sa.Column("local_path", sa.Text(), nullable=False),
        sa.Column("s3_bucket", sa.String(length=255), nullable=True),
        sa.Column("s3_key", sa.Text(), nullable=True),
        sa.Column("generated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("metadata_json", sa.JSON(), nullable=False),
    )
    op.create_index("ix_reports_report_type", "reports", ["report_type"], unique=False)

    op.create_table(
        "producer_quality_snapshots",
        sa.Column("id", sa.String(length=50), primary_key=True),
        sa.Column("producer", sa.String(length=255), nullable=False),
        sa.Column("total_events", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("valid_events", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("invalid_events", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("quality_score", sa.Float(), nullable=False, server_default="100"),
        sa.Column("top_errors_json", sa.JSON(), nullable=False),
        sa.Column("snapshot_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_producer_quality_snapshots_producer", "producer_quality_snapshots", ["producer"], unique=False)


def downgrade() -> None:
    for table, indexes in [
        ("producer_quality_snapshots", ["ix_producer_quality_snapshots_producer"]),
        ("reports", ["ix_reports_report_type"]),
        ("audit_logs", ["ix_audit_logs_resource_id"]),
        ("replay_jobs", ["ix_replay_jobs_quarantine_id"]),
        ("quarantined_events", [
            "ix_quarantined_events_validation_result_id",
            "ix_quarantined_events_event_type",
            "ix_quarantined_events_event_version",
            "ix_quarantined_events_producer",
            "ix_quarantined_events_status",
        ]),
        ("validation_results", [
            "ix_validation_results_event_type",
            "ix_validation_results_event_version",
            "ix_validation_results_producer",
            "ix_validation_results_valid",
        ]),
        ("consumers", ["ix_consumers_name"]),
        ("producers", ["ix_producers_name"]),
        ("contract_versions", ["ix_contract_versions_contract_id", "ix_contract_versions_version"]),
        ("event_contracts", ["ix_event_contracts_event_type"]),
    ]:
        for idx in indexes:
            op.drop_index(idx, table_name=table)
        op.drop_table(table)
