"""Drop NOT NULL from ocpp_events.message_type (legacy column, replaced by event_type).

Revision ID: 004
Revises: 003
Create Date: 2026-05-10
"""
from typing import Sequence, Union
import sqlalchemy as sa
from alembic import op

revision: str = "004"
down_revision: Union[str, None] = "003"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.alter_column("ocpp_events", "message_type", nullable=True)


def downgrade() -> None:
    op.execute("UPDATE ocpp_events SET message_type = event_type WHERE message_type IS NULL")
    op.alter_column("ocpp_events", "message_type", nullable=False)
