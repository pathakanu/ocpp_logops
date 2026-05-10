"""Align DB schema with M1 models — bridge from legacy ocpp_ops tables.

Revision ID: 002
Revises: 001
Create Date: 2026-05-10
"""
from typing import Sequence, Union
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql
from alembic import op

revision: str = "002"
down_revision: Union[str, None] = "001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # ── chargers ──────────────────────────────────────────────────────────────
    op.add_column("chargers", sa.Column("ip_address", sa.String(50)))
    op.add_column("chargers", sa.Column(
        "first_seen_at", sa.DateTime(timezone=True),
        nullable=False, server_default=sa.func.now(),
    ))
    op.add_column("chargers", sa.Column(
        "last_seen_at", sa.DateTime(timezone=True),
        nullable=False, server_default=sa.func.now(),
    ))
    op.add_column("chargers", sa.Column(
        "is_online", sa.Boolean(),
        nullable=False, server_default=sa.false(),
    ))

    # ── connector_state ───────────────────────────────────────────────────────
    op.add_column("connector_state", sa.Column("active_id_tag", sa.String(50)))

    # ── ocpp_events ───────────────────────────────────────────────────────────
    # Add new columns with safe defaults so existing rows satisfy NOT NULL.
    op.add_column("ocpp_events", sa.Column(
        "event_type", sa.String(30),
        nullable=False, server_default="unknown",
    ))
    op.add_column("ocpp_events", sa.Column(
        "raw_line", sa.Text(),
        nullable=False, server_default="",
    ))
    op.add_column("ocpp_events", sa.Column(
        "occurred_at", sa.DateTime(timezone=True),
        nullable=False, server_default=sa.func.now(),
    ))
    op.add_column("ocpp_events", sa.Column(
        "ingested_at", sa.DateTime(timezone=True),
        nullable=False, server_default=sa.func.now(),
    ))
    # Copy legacy received_at into occurred_at / ingested_at for existing rows.
    op.execute("""
        UPDATE ocpp_events
        SET occurred_at  = COALESCE(received_at, now()),
            ingested_at  = COALESCE(received_at, now()),
            event_type   = COALESCE(message_type, 'unknown')
        WHERE received_at IS NOT NULL OR message_type IS NOT NULL
    """)
    # Add indexes to match migration 001 intent.
    op.create_index("idx_events_charger_time", "ocpp_events",
                    ["charger_id", sa.text("occurred_at DESC")],
                    if_not_exists=True)
    op.create_index("idx_events_type_time", "ocpp_events",
                    ["event_type", sa.text("occurred_at DESC")],
                    if_not_exists=True)

    # ── anomalies ─────────────────────────────────────────────────────────────
    op.add_column("anomalies", sa.Column("recommended_action", sa.Text()))

    # ── active_transactions (entire table missing) ────────────────────────────
    op.create_table(
        "active_transactions",
        sa.Column("tx_key", sa.String(100), primary_key=True),
        sa.Column("charger_id", sa.String(50)),
        sa.Column("connector_id", sa.Integer()),
        sa.Column("id_tag", sa.String(50)),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("start_event_id", postgresql.UUID(as_uuid=True)),
    )

    # ── digests ───────────────────────────────────────────────────────────────
    # Old schema has `content` and `anomaly_count`; models expect `content_md`
    # and `total_anomalies`. Add new columns and copy existing data.
    op.add_column("digests", sa.Column("content_md", sa.Text()))
    op.add_column("digests", sa.Column("total_anomalies", sa.Integer()))
    op.execute("UPDATE digests SET content_md = content, total_anomalies = anomaly_count")


def downgrade() -> None:
    op.execute("UPDATE digests SET content = content_md, anomaly_count = total_anomalies")
    op.drop_column("digests", "total_anomalies")
    op.drop_column("digests", "content_md")

    op.drop_table("active_transactions")

    op.drop_column("anomalies", "recommended_action")

    op.drop_index("idx_events_type_time", table_name="ocpp_events")
    op.drop_index("idx_events_charger_time", table_name="ocpp_events")
    op.drop_column("ocpp_events", "ingested_at")
    op.drop_column("ocpp_events", "occurred_at")
    op.drop_column("ocpp_events", "raw_line")
    op.drop_column("ocpp_events", "event_type")

    op.drop_column("connector_state", "active_id_tag")

    op.drop_column("chargers", "is_online")
    op.drop_column("chargers", "last_seen_at")
    op.drop_column("chargers", "first_seen_at")
    op.drop_column("chargers", "ip_address")
