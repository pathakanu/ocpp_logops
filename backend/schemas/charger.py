from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel


class ConnectorStateOut(BaseModel):
    connector_id: int
    status: Optional[str]
    error_code: Optional[str]
    active_id_tag: Optional[str]
    active_tx_id: Optional[int]
    updated_at: Optional[datetime]

    model_config = {"from_attributes": True}


class ChargerOut(BaseModel):
    id: str
    vendor: Optional[str]
    model: Optional[str]
    ip_address: Optional[str]
    first_seen_at: datetime
    last_seen_at: datetime
    is_online: bool
    connectors: List[ConnectorStateOut] = []

    model_config = {"from_attributes": True}
