"""GET /api/v1/anomalies — list shadow anomalies for the dashboard."""
from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.database import get_db
from backend.models.anomaly import Anomaly

router = APIRouter(prefix="/api/v1")


@router.get("/anomalies")
async def list_anomalies(
    status: Optional[str] = Query(default=None, description="Filter by status: shadow/active/resolved"),
    cp_id: Optional[str] = Query(default=None),
    limit: int = Query(default=50, le=200),
    db: AsyncSession = Depends(get_db),
):
    stmt = select(Anomaly).order_by(Anomaly.created_at.desc()).limit(limit)
    if status:
        stmt = stmt.where(Anomaly.status == status)
    if cp_id:
        stmt = stmt.where(Anomaly.charger_id == cp_id)
    rows = await db.execute(stmt)
    return [
        {
            "id": str(a.id),
            "charger_id": a.charger_id,
            "failure_code": a.failure_code,
            "severity": a.severity,
            "confidence": a.confidence,
            "hypothesis": a.hypothesis,
            "recommended_action": a.recommended_action,
            "status": a.status,
            "created_at": a.created_at.isoformat() if a.created_at else None,
        }
        for a in rows.scalars()
    ]
