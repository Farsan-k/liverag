
from langgraph.graph import StateGraph, START, END

from app.graph.state import ResearchState

from app.graph.nodes import (
    research_node,
    retrieve_node,
    structured_evidence_node,
    validate_evidence_node,
    analysis_node,
    verification_node,
    generate_answer_node,
)


def route_after_research(state: ResearchState) -> str:
    """Choose the next node based on the research intent."""

    if state.get("error"):
        return "end"

    research_plan = state.get("research_plan", {})
    intent = research_plan.get("intent")

    # Direct financial facts are retrieved from PostgreSQL.
    if intent == "fact_lookup":
        return "analysis"

    return "retrieve"


def route_after_retrieval(state: ResearchState) -> str:
    """Choose the descriptive or calculation workflow."""

    research_plan = state.get("research_plan", {})

    # Calculations continue through the existing analysis engine.
    if research_plan.get("requires_calculation", False):
        return "analysis"

    # Descriptive questions need structured financial evidence.
    if research_plan.get("intent") == "descriptive":
        return "structured_evidence"

    return "validate_evidence"


def route_after_validation(state: ResearchState) -> str:
    """Continue when evidence is sufficient, or retry retrieval within max_retries."""

    if state.get("is_sufficient", False):
        return "generate_answer"

    if state.get("retry_count", 0) < state.get("max_retries", 0):
        return "retry_retrieve"

    return "end"


def route_after_analysis(state: ResearchState) -> str:
    """Choose whether financial analysis requires verification."""

    research_plan = state.get("research_plan", {})

    # Direct database facts are not calculations.
    if research_plan.get("intent") == "fact_lookup":
        return "generate_answer"

    # Calculations must pass independent verification.
    return "verification"


def route_after_verification(state: ResearchState) -> str:
    """Send verified or blocked results to the response node."""

    return "generate_answer"


def build_research_graph():
    """Build and compile the Finova AI 5-agent LangGraph workflow."""

    graph = StateGraph(ResearchState)

    # Register nodes across all 5 agents.
    graph.add_node("research", research_node)
    graph.add_node("retrieve", retrieve_node)
    graph.add_node("structured_evidence", structured_evidence_node)
    graph.add_node("validate_evidence", validate_evidence_node)
    graph.add_node("analysis", analysis_node)
    graph.add_node("verification", verification_node)
    graph.add_node("generate_answer", generate_answer_node)

    # Start.
    graph.add_edge(START, "research")

    # Agent 1 -> Agent 2 or Agent 3.
    graph.add_conditional_edges(
        "research",
        route_after_research,
        {
            "retrieve": "retrieve",
            "analysis": "analysis",
            "end": END,
        },
    )

    # Agent 2 -> structured evidence, validation, or Agent 3.
    graph.add_conditional_edges(
        "retrieve",
        route_after_retrieval,
        {
            "structured_evidence": "structured_evidence",
            "validate_evidence": "validate_evidence",
            "analysis": "analysis",
        },
    )

    # Structured financial evidence retrieval.
    graph.add_edge(
        "structured_evidence",
        "validate_evidence",
    )

    # Descriptive evidence validation with bounded retry.
    graph.add_conditional_edges(
        "validate_evidence",
        route_after_validation,
        {
            "generate_answer": "generate_answer",
            "retry_retrieve": "retrieve",
            "end": END,
        },
    )

    # Agent 3 -> Agent 4 or Agent 5.
    graph.add_conditional_edges(
        "analysis",
        route_after_analysis,
        {
            "generate_answer": "generate_answer",
            "verification": "verification",
        },
    )

    # Agent 4 -> Agent 5.
    graph.add_conditional_edges(
        "verification",
        route_after_verification,
        {
            "generate_answer": "generate_answer",
        },
    )

    # Agent 5 final report & answer.
    graph.add_edge("generate_answer", END)

    return graph.compile()


research_graph = build_research_graph()
