"""Background task: run the LangGraph classifier after each event is ingested."""
import logging
import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.database import AsyncSessionLocal
from backend.models.anomaly import Anomaly
from backend.models.event import ActiveTransaction, OcppEvent

logger = logging.getLogger(__name__)

_MIN_CONFIDENCE = 0.6


async def run_classifier(
    cp_id: str,
    trigger_event_id: uuid.UUID,
    trigger_event_type: str,
    trigger_event_payload: dict,
) -> None:
    # Import here to avoid circular imports at module load time
    from backend.agents.graph import classifier_graph

    try:
        async with AsyncSessionLocal() as db:
            recent_events, active_txs, cross_events = await _gather_context(
                db, cp_id, trigger_event_id
            )

            state = {
                "cp_id": cp_id,
                "trigger_event_id": str(trigger_event_id),
                "trigger_event_type": trigger_event_type,
                "trigger_event_payload": trigger_event_payload,
                "recent_events": recent_events,
                "active_transactions": active_txs,
                "cross_charger_context": {"events": cross_events},
                "raw_detections": [],
                "enriched_anomalies": [],
            }

            final_state = await classifier_graph.ainvoke(state)
            await _persist_shadow_anomalies(db, cp_id, trigger_event_id, final_state)
            await db.commit()

    except Exception:
        logger.exception(
            "classifier_worker failed: cp=%s event_id=%s type=%s",
            cp_id, trigger_event_id, trigger_event_type,
        )


async def _gather_context(
    db: AsyncSession,
    cp_id: str,
    trigger_event_id: uuid.UUID,
) -> tuple[list[dict], list[dict], list[dict]]:
    cutoff_30m = datetime.now(tz=timezone.utc) - timedelta(minutes=30)
    cutoff_5m = datetime.now(tz=timezone.utc) - timedelta(minutes=5)

    # Recent events for this CP — last 50, last 30 min, DESC
    rows = await db.execute(
        select(OcppEvent)
        .where(OcppEvent.charger_id == cp_id)
        .where(OcppEvent.occurred_at >= cutoff_30m)
        .order_by(OcppEvent.occurred_at.desc())
        .limit(50)
    )
    recent_events = [
        {
            "event_type": e.event_type,
            "payload": e.payload or {},
            "occurred_at": e.occurred_at.isoformat() if e.occurred_at else "",
        }
        for e in rows.scalars()
    ]

    # Open transactions for this CP
    tx_rows = await db.execute(
        select(ActiveTransaction).where(ActiveTransaction.charger_id == cp_id)
    )
    active_txs = [
        {
            "tx_key": t.tx_key,
            "connector_id": t.connector_id,
            "started_at": t.started_at.isoformat() if t.started_at else "",
            "id_tag": t.id_tag,
        }
        for t in tx_rows.scalars()
    ]

    # Cross-charger status_update events in the last 5 min (for F11)
    cross_rows = await db.execute(
        select(OcppEvent)
        .where(OcppEvent.event_type == "status_update")
        .where(OcppEvent.occurred_at >= cutoff_5m)
    )
    cross_events = [
        {"cp_id": e.charger_id, "payload": e.payload or {}}
        for e in cross_rows.scalars()
    ]

    return recent_events, active_txs, cross_events


async def _persist_shadow_anomalies(
    db: AsyncSession,
    cp_id: str,
    trigger_event_id: uuid.UUID,
    final_state: dict,
) -> None:
    for anomaly in final_state.get("enriched_anomalies", []):
        confidence = anomaly.get("confidence", 0.0)
        if confidence < _MIN_CONFIDENCE:
            logger.debug(
                "dropping low-confidence anomaly %s (%.2f) for cp=%s",
                anomaly.get("failure_code"), confidence, cp_id,
            )
            continue

        db.add(Anomaly(
            charger_id=cp_id,
            failure_code=anomaly["failure_code"],
            severity=anomaly["severity"],
            confidence=confidence,
            hypothesis=anomaly.get("hypothesis", ""),
            recommended_action=anomaly.get("recommended_action", ""),
            status="shadow",
            trigger_event_id=trigger_event_id,
        ))
        logger.info(
            "shadow anomaly: cp=%s code=%s sev=%s conf=%.2f",
            cp_id, anomaly["failure_code"], anomaly["severity"], confidence,
        )
        # Broadcast shadow anomaly to dashboard
        import asyncio
        from backend.websocket.manager import manager
        asyncio.create_task(manager.broadcast("anomaly_shadow", {
            "charger_id": cp_id,
            "failure_code": anomaly["failure_code"],
            "severity": anomaly["severity"],
            "confidence": confidence,
            "hypothesis": anomaly.get("hypothesis", ""),
            "recommended_action": anomaly.get("recommended_action", ""),
            "status": "shadow",
        }))
