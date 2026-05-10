"""LangGraph node functions for the anomaly classifier pipeline."""
import json
import logging
import re

from backend.agents.llm import get_llm
from backend.agents.prompts.classifier import build_enrich_messages
from backend.agents.rules import detect_anomalies
from backend.agents.state import ClassifierState

logger = logging.getLogger(__name__)


async def detect_node(state: ClassifierState) -> ClassifierState:
    detections = detect_anomalies(state)
    logger.debug(
        "detect_node: cp=%s trigger=%s → %d candidates",
        state["cp_id"], state["trigger_event_type"], len(detections),
    )
    return {**state, "raw_detections": detections}


async def enrich_node(state: ClassifierState) -> ClassifierState:
    llm = get_llm(temperature=0.1)
    enriched = []

    for detection in state["raw_detections"]:
        messages = build_enrich_messages(state, detection)
        try:
            response = await llm.ainvoke(messages)
            text = response.content.strip()
            # Strip possible markdown code fences
            text = re.sub(r"^```(?:json)?\s*", "", text)
            text = re.sub(r"\s*```$", "", text)
            match = re.search(r"\{.*\}", text, re.DOTALL)
            if match:
                data = json.loads(match.group())
                detection["hypothesis"] = data.get("hypothesis") or detection["hypothesis"]
                detection["recommended_action"] = data.get("recommended_action", "")
        except Exception as exc:
            logger.warning(
                "LLM enrichment failed for %s on cp=%s: %s",
                detection["failure_code"], state["cp_id"], exc,
            )
        enriched.append(detection)

    return {**state, "enriched_anomalies": enriched}
