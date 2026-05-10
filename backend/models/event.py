from datetime import datetime
import uuid
from sqlalchemy import Column, DateTime, Integer, String, Text, UUID
from sqlalchemy.dialects.postgresql import JSONB
from backend.database import Base


class OcppEvent(Base):
    __tablename__ = "ocpp_events"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    charger_id = Column(String(50), index=True)
    event_type = Column(String(30), nullable=False, index=True)
    connector_id = Column(Integer)
    payload = Column(JSONB, nullable=False)
    raw_line = Column(Text, nullable=False)
    occurred_at = Column(DateTime(timezone=True), nullable=False, index=True)
    ingested_at = Column(DateTime(timezone=True), default=datetime.utcnow, nullable=False)


class ActiveTransaction(Base):
    __tablename__ = "active_transactions"

    tx_key = Column(String(100), primary_key=True)  # "{cp_id}:{connector_id}"
    charger_id = Column(String(50))
    connector_id = Column(Integer)
    id_tag = Column(String(50))
    started_at = Column(DateTime(timezone=True), nullable=False)
    start_event_id = Column(UUID(as_uuid=True))
