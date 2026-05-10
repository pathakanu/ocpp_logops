"""LLM prompt for anomaly enrichment (hypothesis + recommended_action)."""
import json

from langchain_core.messages import HumanMessage, SystemMessage

_SYSTEM = """You are an OCPP 1.6 fleet operations expert for EV charge point operators.
Given a detected anomaly on a charger, produce a concise root-cause hypothesis and a
specific recommended action for the field operations team.

Respond with ONLY valid JSON — no markdown, no explanation:
{"hypothesis": "...", "recommended_action": "..."}

Rules:
- hypothesis: 1-2 sentences, explain the most likely root cause given the event context
- recommended_action: a concrete, actionable step (check X, restart Y, escalate to Z)
- If context is insufficient, say so briefly rather than guessing wildly"""


def build_enrich_messages(state: dict, anomaly: dict) -> list:
    recent_summary = "\n".join(
        f"  [{e.get('occurred_at', '?')}] {e['event_type']}: {json.dumps(e.get('payload') or {})}"
        for e in state["recent_events"][:20]
    )
    human_text = (
        f"Anomaly {anomaly['failure_code']} on charger {state['cp_id']}\n"
        f"Severity: {anomaly['severity']}\n"
        f"Initial hypothesis: {anomaly['hypothesis']}\n\n"
        f"Trigger event: {state['trigger_event_type']}\n"
        f"Trigger payload: {json.dumps(state['trigger_event_payload'])}\n\n"
        f"Recent events (last 20, newest first):\n{recent_summary}"
    )
    return [SystemMessage(content=_SYSTEM), HumanMessage(content=human_text)]
