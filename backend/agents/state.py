from typing import TypedDict


class ClassifierState(TypedDict):
    cp_id: str
    trigger_event_id: str
    trigger_event_type: str
    trigger_event_payload: dict
    recent_events: list[dict]       # last 50 events for this CP (last 30 min), DESC
    active_transactions: list[dict] # open transactions for this CP
    cross_charger_context: dict     # {"events": [...]} for F11
    raw_detections: list[dict]      # output of detect node
    enriched_anomalies: list[dict]  # output of enrich node
