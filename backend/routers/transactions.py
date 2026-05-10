"""GET /api/v1/transactions/active — list open charging sessions."""
from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.database import get_db
from backend.models.event import ActiveTransaction

router = APIRouter(prefix="/api/v1")


@router.get("/transactions/active")
async def list_active_transactions(db: AsyncSession = Depends(get_db)):
    rows = await db.execute(
        select(ActiveTransaction).order_by(ActiveTransaction.started_at.desc())
    )
    now = datetime.now(tz=timezone.utc)
    return [
        {
            "tx_key": t.tx_key,
            "charger_id": t.charger_id,
            "connector_id": t.connector_id,
            "id_tag": t.id_tag,
            "started_at": t.started_at.isoformat() if t.started_at else None,
            "duration_minutes": round(
                (now - t.started_at.replace(tzinfo=timezone.utc)).total_seconds() / 60, 1
            )
            if t.started_at
            else None,
        }
        for t in rows.scalars()
    ]
