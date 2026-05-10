"""Initial schema — all M1 tables.

Revision ID: 001
Revises:
Create Date: 2026-05-10
"""
from typing import Sequence, Union
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql
from alembic import op

revision: str = "001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute('CREATE EXTENSION IF NOT EXISTS "pgcrypto"')

    op.create_table(
        "chargers",
        sa.Column("id", sa.String(50), primary_key=True),
        sa.Column("vendor", sa.String(100)),
        sa.Column("model", sa.String(100)),
        sa.Column("ip_address", sa.String(50)),
        sa.Column("first_seen_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("is_online", sa.Boolean(), nullable=False, server_default="false"),
    )

    op.create_table(
        "connector_state",
        sa.Column("charger_id", sa.String(50), sa.ForeignKey("chargers.id"), primary_key=True),
        sa.Column("connector_id", sa.Integer(), primary_key=True),
        sa.Column("status", sa.String(30)),
        sa.Column("error_code", sa.String(50)),
        sa.Column("active_id_tag", sa.String(50)),
        sa.Column("active_tx_id", sa.Integer()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )

    op.create_table(
        "ocpp_events",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("charger_id", sa.String(50)),
        sa.Column("event_type", sa.String(30), nullable=False),
        sa.Column("connector_id", sa.Integer()),
        sa.Column("payload", postgresql.JSONB(), nullable=False),
        sa.Column("raw_line", sa.Text(), nullable=False),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ingested_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("idx_events_charger_time", "ocpp_events", ["charger_id", sa.text("occurred_at DESC")])
    op.create_index("idx_events_type_time", "ocpp_events", ["event_type", sa.text("occurred_at DESC")])

    op.create_table(
        "active_transactions",
        sa.Column("tx_key", sa.String(100), primary_key=True),
        sa.Column("charger_id", sa.String(50)),
        sa.Column("connector_id", sa.Integer()),
        sa.Column("id_tag", sa.String(50)),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("start_event_id", postgresql.UUID(as_uuid=True)),
    )

    op.create_table(
        "anomalies",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("charger_id", sa.String(50)),
        sa.Column("failure_code", sa.String(5), nullable=False),
        sa.Column("severity", sa.String(2), nullable=False),
        sa.Column("confidence", sa.Float(), nullable=False),
        sa.Column("hypothesis", sa.Text(), nullable=False),
        sa.Column("recommended_action", sa.Text()),
        sa.Column("status", sa.String(20), server_default="active"),
        sa.Column("trigger_event_id", postgresql.UUID(as_uuid=True)),
        sa.Column("resolved_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("idx_anomalies_charger", "anomalies", ["charger_id", "status", sa.text("created_at DESC")])
    op.create_index("idx_anomalies_severity", "anomalies", ["severity", "status", sa.text("created_at DESC")])

    op.create_table(
        "alerts",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("anomaly_id", postgresql.UUID(as_uuid=True)),
        sa.Column("channel", sa.String(20), nullable=False),
        sa.Column("payload", postgresql.JSONB()),
        sa.Column("status", sa.String(20)),
        sa.Column("sent_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )

    op.create_table(
        "digests",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("digest_date", sa.Date(), nullable=False, unique=True),
        sa.Column("content_md", sa.Text(), nullable=False),
        sa.Column("fleet_uptime_pct", sa.Float()),
        sa.Column("total_anomalies", sa.Integer()),
        sa.Column("p0_count", sa.Integer()),
        sa.Column("p1_count", sa.Integer()),
        sa.Column("p2_count", sa.Integer()),
        sa.Column("sent_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )


def downgrade() -> None:
    op.drop_table("digests")
    op.drop_table("alerts")
    op.drop_index("idx_anomalies_severity", table_name="anomalies")
    op.drop_index("idx_anomalies_charger", table_name="anomalies")
    op.drop_table("anomalies")
    op.drop_table("active_transactions")
    op.drop_index("idx_events_type_time", table_name="ocpp_events")
    op.drop_index("idx_events_charger_time", table_name="ocpp_events")
    op.drop_table("ocpp_events")
    op.drop_table("connector_state")
    op.drop_table("chargers")
