"""POST /ingest — receives ParsedEvent from the collector and persists it."""
import asyncio
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Header, HTTPException
from sqlalchemy import select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from backend.config import settings
from backend.database import get_db
from backend.models.charger import Charger, ConnectorState
from backend.models.event import OcppEvent, ActiveTransaction
from backend.schemas.event import ParsedEventIn

router = APIRouter()


def _require_internal(x_internal_token: str = Header(default="")):
    if settings.internal_secret and x_internal_token != settings.internal_secret:
        raise HTTPException(status_code=401, detail="invalid internal token")


@router.post("/ingest", dependencies=[Depends(_require_internal)])
async def ingest_event(event: ParsedEventIn, db: AsyncSession = Depends(get_db)):
    now = datetime.now(tz=timezone.utc)

    # 1. Upsert charger record if this event has a cp_id
    if event.cp_id:
        await _upsert_charger(db, event, now)

    # 2. Write the event to ocpp_events
    db_event = OcppEvent(
        charger_id=event.cp_id,
        event_type=event.event_type,
        connector_id=event.connector_id,
        payload=event.model_dump(mode="json"),
        raw_line=event.raw_line,
        occurred_at=event.timestamp.replace(tzinfo=timezone.utc)
        if event.timestamp.tzinfo is None
        else event.timestamp,
        ingested_at=now,
    )
    db.add(db_event)
    await db.flush()  # get the generated id

    # 3. Handle stateful side-effects per event type
    if event.event_type == "status_update" and event.cp_id and event.connector_id is not None:
        await _upsert_connector_state(db, event, now)

    elif event.event_type == "start_transaction" and event.cp_id and event.connector_id is not None:
        await _open_transaction(db, event, db_event.id, now)

    elif event.event_type == "stop_transaction" and event.cp_id and event.transaction_id is not None:
        await _close_transaction(db, event)

    elif event.event_type in ("cp_connected", "boot_notification") and event.cp_id:
        await _set_online(db, event.cp_id, online=True, now=now)

    elif event.event_type == "cp_disconnected" and event.cp_id:
        await _set_online(db, event.cp_id, online=False, now=now)

    await db.commit()

    # Broadcast to dashboard WebSocket clients
    from backend.websocket.manager import manager
    asyncio.create_task(manager.broadcast("event_ingested", {
        "cp_id": event.cp_id,
        "event_type": event.event_type,
        "connector_id": event.connector_id,
        "payload": event.model_dump(mode="json"),
        "occurred_at": db_event.occurred_at.isoformat() if db_event.occurred_at else None,
    }))

    # Broadcast charger online/offline state changes
    if event.event_type in ("cp_connected", "boot_notification", "cp_disconnected") and event.cp_id:
        asyncio.create_task(manager.broadcast("charger_update", {
            "cp_id": event.cp_id,
            "is_online": event.event_type != "cp_disconnected",
        }))

    # Kick off M2 anomaly classifier in the background (shadow mode — no alerts)
    if event.cp_id:
        from backend.workers.classifier_worker import run_classifier
        asyncio.create_task(
            run_classifier(
                cp_id=event.cp_id,
                trigger_event_id=db_event.id,
                trigger_event_type=event.event_type,
                trigger_event_payload=event.model_dump(mode="json"),
            )
        )

    return {"status": "ok", "event_id": str(db_event.id)}


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

async def _upsert_charger(db: AsyncSession, event: ParsedEventIn, now: datetime):
    stmt = pg_insert(Charger).values(
        id=event.cp_id,
        vendor=event.vendor,
        model=event.model,
        ip_address=event.ip_address,
        first_seen_at=now,
        last_seen_at=now,
        is_online=True,
    ).on_conflict_do_update(
        index_elements=["id"],
        set_={
            "last_seen_at": now,
            # Only overwrite vendor/model/ip if they arrive in this event
            **({} if not event.vendor else {"vendor": event.vendor}),
            **({} if not event.model else {"model": event.model}),
            **({} if not event.ip_address else {"ip_address": event.ip_address}),
        },
    )
    await db.execute(stmt)


async def _upsert_connector_state(db: AsyncSession, event: ParsedEventIn, now: datetime):
    stmt = pg_insert(ConnectorState).values(
        charger_id=event.cp_id,
        connector_id=event.connector_id,
        status=event.status,
        error_code=event.error_code,
        updated_at=now,
    ).on_conflict_do_update(
        index_elements=["charger_id", "connector_id"],
        set_={
            "status": event.status,
            "error_code": event.error_code,
            "updated_at": now,
        },
    )
    await db.execute(stmt)


async def _open_transaction(db: AsyncSession, event: ParsedEventIn, event_id, now: datetime):
    tx_key = f"{event.cp_id}:{event.connector_id}"
    stmt = pg_insert(ActiveTransaction).values(
        tx_key=tx_key,
        charger_id=event.cp_id,
        connector_id=event.connector_id,
        id_tag=event.id_tag,
        started_at=event.timestamp.replace(tzinfo=timezone.utc)
        if event.timestamp.tzinfo is None
        else event.timestamp,
        start_event_id=event_id,
    ).on_conflict_do_update(
        index_elements=["tx_key"],
        set_={
            "id_tag": event.id_tag,
            "started_at": event.timestamp,
            "start_event_id": event_id,
        },
    )
    await db.execute(stmt)

    # Also update connector state to show active tag and tx
    cs_stmt = pg_insert(ConnectorState).values(
        charger_id=event.cp_id,
        connector_id=event.connector_id,
        status="Charging",
        active_id_tag=event.id_tag,
        updated_at=now,
    ).on_conflict_do_update(
        index_elements=["charger_id", "connector_id"],
        set_={
            "status": "Charging",
            "active_id_tag": event.id_tag,
            "updated_at": now,
        },
    )
    await db.execute(cs_stmt)


async def _close_transaction(db: AsyncSession, event: ParsedEventIn):
    # Find and delete the active transaction by tx_id match
    result = await db.execute(
        select(ActiveTransaction).where(ActiveTransaction.charger_id == event.cp_id)
    )
    for tx in result.scalars():
        await db.delete(tx)

    # Clear active_id_tag from connector state (connector_id unknown at stop, clear all for cp)
    await db.execute(
        update(ConnectorState)
        .where(ConnectorState.charger_id == event.cp_id)
        .values(active_id_tag=None, active_tx_id=None)
    )


async def _set_online(db: AsyncSession, cp_id: str, online: bool, now: datetime):
    await db.execute(
        update(Charger)
        .where(Charger.id == cp_id)
        .values(is_online=online, last_seen_at=now)
    )
