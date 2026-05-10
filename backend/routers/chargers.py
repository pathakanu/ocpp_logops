"""GET /api/v1/chargers — fleet overview."""
from typing import List

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession

from backend.database import get_db
from backend.models.charger import Charger
from backend.schemas.charger import ChargerOut

router = APIRouter(prefix="/api/v1/chargers", tags=["chargers"])


@router.get("", response_model=List[ChargerOut])
async def list_chargers(db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(Charger)
        .options(selectinload(Charger.connectors))
        .order_by(Charger.id)
    )
    return result.scalars().all()


@router.get("/{charger_id}", response_model=ChargerOut)
async def get_charger(charger_id: str, db: AsyncSession = Depends(get_db)):
    from fastapi import HTTPException
    result = await db.execute(
        select(Charger)
        .options(selectinload(Charger.connectors))
        .where(Charger.id == charger_id)
    )
    charger = result.scalar_one_or_none()
    if not charger:
        raise HTTPException(status_code=404, detail="charger not found")
    return charger
