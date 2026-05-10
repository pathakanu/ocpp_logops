"""GET /api/v1/events — event history with filtering."""
from datetime import datetime
from typing import List, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.database import get_db
from backend.models.event import OcppEvent
from backend.schemas.event import EventOut

router = APIRouter(prefix="/api/v1/events", tags=["events"])


@router.get("", response_model=List[EventOut])
async def list_events(
    cp_id: Optional[str] = Query(default=None),
    event_type: Optional[str] = Query(default=None),
    since: Optional[datetime] = Query(default=None),
    until: Optional[datetime] = Query(default=None),
    limit: int = Query(default=50, le=500),
    db: AsyncSession = Depends(get_db),
):
    q = select(OcppEvent).order_by(OcppEvent.occurred_at.desc())

    if cp_id:
        q = q.where(OcppEvent.charger_id == cp_id)
    if event_type:
        q = q.where(OcppEvent.event_type == event_type)
    if since:
        q = q.where(OcppEvent.occurred_at >= since)
    if until:
        q = q.where(OcppEvent.occurred_at <= until)

    q = q.limit(limit)
    result = await db.execute(q)
    return result.scalars().all()
