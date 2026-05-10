from datetime import datetime
from sqlalchemy import Boolean, Column, DateTime, Integer, String, ForeignKey
from sqlalchemy.orm import relationship
from backend.database import Base


class Charger(Base):
    __tablename__ = "chargers"

    id = Column(String(50), primary_key=True)
    vendor = Column(String(100))
    model = Column(String(100))
    ip_address = Column(String(50))
    first_seen_at = Column(DateTime(timezone=True), default=datetime.utcnow, nullable=False)
    last_seen_at = Column(DateTime(timezone=True), default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)
    is_online = Column(Boolean, default=False, nullable=False)

    connectors = relationship("ConnectorState", back_populates="charger", cascade="all, delete-orphan")


class ConnectorState(Base):
    __tablename__ = "connector_state"

    charger_id = Column(String(50), ForeignKey("chargers.id"), primary_key=True)
    connector_id = Column(Integer, primary_key=True)
    status = Column(String(30))
    error_code = Column(String(50))
    active_id_tag = Column(String(50))
    active_tx_id = Column(Integer)
    updated_at = Column(DateTime(timezone=True), default=datetime.utcnow, onupdate=datetime.utcnow)

    charger = relationship("Charger", back_populates="connectors")
