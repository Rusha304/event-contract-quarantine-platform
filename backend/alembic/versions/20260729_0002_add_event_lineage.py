from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "20260729_0002"
down_revision = "20260703_0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "event_lineage",
        sa.Column("id", sa.String(length=50), primary_key=True),
        sa.Column("event_type", sa.String(length=255), nullable=False),
        sa.Column("event_version", sa.String(length=50), nullable=False),
        sa.Column("producer", sa.String(length=255), nullable=False),
        sa.Column("kafka_topic", sa.String(length=255), nullable=False),
        sa.Column("kafka_partition", sa.Integer(), nullable=False),
        sa.Column("kafka_offset", sa.BigInteger(), nullable=False),
        sa.Column("contract_version_id", sa.String(length=50), nullable=True),
        sa.Column(
            "validation_result_id",
            sa.String(length=50),
            sa.ForeignKey("validation_results.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "quarantined_event_id",
            sa.String(length=50),
            sa.ForeignKey("quarantined_events.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("outcome", sa.String(length=50), nullable=False),
        sa.Column("routed_to", sa.String(length=255), nullable=False, server_default=""),
        sa.Column("raw_payload_json", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    for col in [
        "event_type",
        "producer",
        "kafka_topic",
        "outcome",
        "validation_result_id",
        "quarantined_event_id",
    ]:
        op.create_index(f"ix_event_lineage_{col}", "event_lineage", [col], unique=False)

    with op.batch_alter_table("quarantined_events") as batch_op:
        batch_op.add_column(sa.Column("kafka_topic", sa.String(length=255), nullable=True))
        batch_op.add_column(sa.Column("kafka_partition", sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column("kafka_offset", sa.BigInteger(), nullable=True))
        batch_op.add_column(sa.Column("contract_version_id", sa.String(length=50), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("quarantined_events") as batch_op:
        batch_op.drop_column("contract_version_id")
        batch_op.drop_column("kafka_offset")
        batch_op.drop_column("kafka_partition")
        batch_op.drop_column("kafka_topic")

    for col in [
        "quarantined_event_id",
        "validation_result_id",
        "outcome",
        "kafka_topic",
        "producer",
        "event_type",
    ]:
        op.drop_index(f"ix_event_lineage_{col}", table_name="event_lineage")
    op.drop_table("event_lineage")
