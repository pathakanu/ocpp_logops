"""Deterministic anomaly detection rules (F01–F12).

F02 is deliberately excluded — it is absence-of-event based and requires a scheduler,
not event-driven triggering. It will be added in the APScheduler worker (M5).
"""
import logging
from datetime import datetime, timezone, timedelta

logger = logging.getLogger(__name__)

_SEVERITY = {
    "F01": "P0", "F03": "P1", "F04": "P1", "F05": "P0",
    "F06": "P1", "F07": "P1", "F08": "P2", "F09": "P1",
    "F10": "P2", "F11": "P0", "F12": "P1",
}

_DEFAULT_HYPOTHESIS = {
    "F01": "Connector entered Faulted/Unavailable state.",
    "F03": "Repeated authorization attempts with no session started — possible RFID or auth service issue.",
    "F04": "Authorization not followed by transaction start — possible connector or backend auth failure.",
    "F05": "Charger reported a non-nominal error code in StatusNotification.",
    "F06": "Transaction open for >2 hours without a stop event — possible billing gap.",
    "F07": "Charger disconnected 3+ times in 30 minutes — possible network instability.",
    "F08": "Active transaction >15 min with no meter values received — metering may be broken.",
    "F09": "Charger disconnected immediately after connecting — connection flapping detected.",
    "F10": "Increasing frequency of Faulted status — charger may be degrading.",
    "F11": "3 or more chargers went Faulted/Unavailable within 5 minutes — possible site-level outage.",
    "F12": "Transaction stopped due to abnormal reason (PowerLoss/EVDisconnected/HardReset).",
}


def _parse_dt(s: str) -> datetime | None:
    if not s:
        return None
    try:
        dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except (ValueError, TypeError):
        return None


def _add(results: list, code: str, confidence: float) -> None:
    if not any(r["failure_code"] == code for r in results):
        results.append({
            "failure_code": code,
            "severity": _SEVERITY[code],
            "confidence": confidence,
            "hypothesis": _DEFAULT_HYPOTHESIS[code],
            "recommended_action": "",
        })


def detect_anomalies(state: dict) -> list[dict]:
    results: list[dict] = []
    event_type: str = state["trigger_event_type"]
    payload: dict = state["trigger_event_payload"] or {}
    recent: list[dict] = state["recent_events"]          # DESC, last 30 min
    active_txs: list[dict] = state["active_transactions"]
    cross_events: list[dict] = state.get("cross_charger_context", {}).get("events", [])
    now = datetime.now(tz=timezone.utc)

    # F01 — connector Faulted/Unavailable
    if event_type == "status_update" and payload.get("status") in ("Faulted", "Unavailable"):
        _add(results, "F01", 0.95)

    # F05 — non-nominal error_code in StatusNotification
    if event_type == "status_update":
        err = payload.get("error_code") or "NoError"
        if err not in ("NoError", ""):
            _add(results, "F05", 0.95)

    # F12 — abnormal stop reason
    if event_type == "stop_transaction":
        reason = payload.get("reason") or ""
        if reason in ("PowerLoss", "EVDisconnected", "HardReset"):
            _add(results, "F12", 0.92)

    # F09 — cp_disconnected immediately after cp_connected (within last 3 non-unknown events)
    if event_type == "cp_disconnected":
        visible = [e for e in recent if e["event_type"] != "unknown"]
        # recent[0] is the current event; look at the next few for a prior cp_connected
        for e in visible[:4]:
            if e["event_type"] == "cp_connected":
                _add(results, "F09", 0.85)
                break

    # F07 — >=3 disconnects in 30 min
    if event_type == "cp_disconnected":
        disconnects = sum(1 for e in recent if e["event_type"] == "cp_disconnected")
        if disconnects >= 3:
            _add(results, "F07", 0.90)

    # F03 — >=3 authorize, no start_transaction in last 10 min
    if event_type == "authorize":
        cutoff = now - timedelta(minutes=10)
        window = [e for e in recent if (_parse_dt(e.get("occurred_at")) or now) >= cutoff]
        auth_count = sum(1 for e in window if e["event_type"] == "authorize")
        has_start = any(e["event_type"] == "start_transaction" for e in window)
        if auth_count >= 3 and not has_start:
            _add(results, "F03", 0.85)

    # F04 — authorize not followed by start_transaction in 3 min
    if event_type == "authorize":
        cutoff = now - timedelta(minutes=3)
        window = [e for e in recent if (_parse_dt(e.get("occurred_at")) or now) >= cutoff]
        has_auth = any(e["event_type"] == "authorize" for e in window)
        has_start = any(e["event_type"] == "start_transaction" for e in window)
        if has_auth and not has_start:
            _add(results, "F04", 0.78)

    # F06 — active transaction open >2 hours
    for tx in active_txs:
        started = _parse_dt(tx.get("started_at", ""))
        if started and (now - started) > timedelta(hours=2):
            _add(results, "F06", 0.88)
            break

    # F08 — active transaction >15 min, no meter_values
    if not any(r["failure_code"] == "F06" for r in results):
        for tx in active_txs:
            started = _parse_dt(tx.get("started_at", ""))
            if started and (now - started) > timedelta(minutes=15):
                has_meter = any(e["event_type"] == "meter_values" for e in recent)
                if not has_meter:
                    _add(results, "F08", 0.80)
                    break

    # F10 — increasing Faulted frequency (simplified: 3+ Faulted events in current 30-min window)
    if event_type == "status_update":
        faulted = sum(
            1 for e in recent
            if e["event_type"] == "status_update"
            and (e.get("payload") or {}).get("status") in ("Faulted", "Unavailable")
        )
        if faulted >= 3:
            _add(results, "F10", 0.70)

    # F11 — F01 on >=3 distinct chargers within 5 min (cross-charger)
    if event_type == "status_update" and payload.get("status") in ("Faulted", "Unavailable"):
        affected = {
            e["cp_id"]
            for e in cross_events
            if (e.get("payload") or {}).get("status") in ("Faulted", "Unavailable")
            and e.get("cp_id")
        }
        if len(affected) >= 3:
            _add(results, "F11", 0.88)

    return results
