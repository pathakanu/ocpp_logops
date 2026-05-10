"""LangGraph anomaly classifier — detect → enrich → END."""
from langgraph.graph import END, StateGraph

from backend.agents.nodes import detect_node, enrich_node
from backend.agents.state import ClassifierState


def _has_detections(state: ClassifierState) -> str:
    return "enrich" if state["raw_detections"] else END


def build_graph():
    g = StateGraph(ClassifierState)
    g.add_node("detect", detect_node)
    g.add_node("enrich", enrich_node)
    g.set_entry_point("detect")
    g.add_conditional_edges("detect", _has_detections, {"enrich": "enrich", END: END})
    g.add_edge("enrich", END)
    return g.compile()


classifier_graph = build_graph()
