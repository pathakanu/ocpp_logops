from datetime import datetime
import uuid
from sqlalchemy import Column, DateTime, String, UUID
from sqlalchemy.dialects.postgresql import JSONB
from backend.database import Base


class Alert(Base):
    __tablename__ = "alerts"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    anomaly_id = Column(UUID(as_uuid=True))
    channel = Column(String(20), nullable=False)   # slack/whatsapp/jira
    payload = Column(JSONB)
    status = Column(String(20))                    # sent/failed
    sent_at = Column(DateTime(timezone=True), default=datetime.utcnow, nullable=False)
