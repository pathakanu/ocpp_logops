from datetime import datetime
import uuid
from sqlalchemy import Column, Date, DateTime, Float, Integer, String, Text, UUID
from backend.database import Base


class Digest(Base):
    __tablename__ = "digests"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    digest_date = Column(Date, nullable=False, unique=True)
    content_md = Column(Text, nullable=False)
    fleet_uptime_pct = Column(Float)
    total_anomalies = Column(Integer)
    p0_count = Column(Integer)
    p1_count = Column(Integer)
    p2_count = Column(Integer)
    sent_at = Column(DateTime(timezone=True))
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow, nullable=False)
