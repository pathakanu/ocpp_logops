"""Allow ocpp_events.charger_id to be NULL for system-level events (server_start, etc.).

Revision ID: 003
Revises: 002
Create Date: 2026-05-10
"""
from typing import Sequence, Union
import sqlalchemy as sa
from alembic import op

revision: str = "003"
down_revision: Union[str, None] = "002"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.alter_column("ocpp_events", "charger_id", nullable=True)


def downgrade() -> None:
    op.alter_column("ocpp_events", "charger_id", nullable=False)
