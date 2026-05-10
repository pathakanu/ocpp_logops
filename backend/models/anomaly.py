from datetime import datetime
import uuid
from sqlalchemy import Column, DateTime, Float, String, Text, UUID
from backend.database import Base


class Anomaly(Base):
    __tablename__ = "anomalies"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    charger_id = Column(String(50), index=True)
    failure_code = Column(String(5), nullable=False)   # F01–F12
    severity = Column(String(2), nullable=False)        # P0/P1/P2
    confidence = Column(Float, nullable=False)
    hypothesis = Column(Text, nullable=False)
    recommended_action = Column(Text)
    status = Column(String(20), default="active", index=True)  # active/resolved/suppressed/shadow
    trigger_event_id = Column(UUID(as_uuid=True))
    resolved_at = Column(DateTime(timezone=True))
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow, nullable=False, index=True)
