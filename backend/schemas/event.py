from datetime import datetime
from typing import Optional, Any
from uuid import UUID
from pydantic import BaseModel


class ParsedEventIn(BaseModel):
    """Mirrors collector.parser.ParsedEvent — received on POST /ingest."""
    raw_line: str
    timestamp: datetime
    event_type: str
    cp_id: Optional[str] = None
    connector_id: Optional[int] = None
    model: Optional[str] = None
    vendor: Optional[str] = None
    id_tag: Optional[str] = None
    status: Optional[str] = None
    error_code: Optional[str] = None
    transaction_id: Optional[int] = None
    stop_reason: Optional[str] = None
    entry_count: Optional[int] = None
    ip_address: Optional[str] = None
    error_detail: Optional[str] = None


class EventOut(BaseModel):
    id: UUID
    charger_id: Optional[str]
    event_type: str
    connector_id: Optional[int]
    payload: Any
    raw_line: str
    occurred_at: datetime
    ingested_at: datetime

    model_config = {"from_attributes": True}
