"""End-to-end Phase 2 RAG Pipeline & Phase 3 Multi-Agent Runner."""

from __future__ import annotations

from typing import Any

from app.graph.workflow import research_graph
from app.validation import FALLBACK_ANSWER


def run_rag_pipeline(
    question: str,
    *,
    limit: int = 5,
    max_retries: int = 1,
) -> dict[str, Any]:
    """
    Execute the complete end-to-end financial RAG & 5-Agent LangGraph workflow:
    1. Query Understanding (Research Agent)
    2. Query Processing & Multi-Query Hybrid Retrieval (Retrieval Agent)
    3. Structured Evidence & Deterministic Calculations (Financial Analysis Agent)
    4. Evidence & Calculation Verification (Verification Agent)
    5. Source Citations & Structured Report Generation (Report Generation Agent)
    """
    if not isinstance(question, str) or not question.strip():
        raise ValueError("Question cannot be empty.")

    if limit < 1 or limit > 10:
        raise ValueError("Limit must be between 1 and 10.")

    if max_retries < 0 or max_retries > 3:
        raise ValueError("max_retries must be between 0 and 3.")

    final_state = research_graph.invoke(
        {
            "question": question.strip(),
            "limit": limit,
            "retry_count": 0,
            "max_retries": max_retries,
        }
    )

    plan = final_state.get("research_plan") or {}
    analysis = final_state.get("analysis") or {}
    sources = final_state.get("sources") or []
    verification = final_state.get("verification_details") or {
        "verified": final_state.get("verification_result", True),
        "errors": final_state.get("verification_errors") or [],
    }

    evidence_distinction = {
        "narrative_sources_count": sum(
            1
            for s in sources
            if s.get("source_type") in {None, "narrative_chunk", "financial_driver_evidence"}
        ),
        "structured_metrics_count": (
            len(final_state.get("structured_evidence") or [])
            + len(analysis.get("facts") or [])
        ),
        "calculated_results_count": len(analysis.get("calculations") or []),
    }

    return {
        "question": question.strip(),
        "answer": final_state.get("answer") or FALLBACK_ANSWER,
        "sources": sources,
        "research_plan": plan,
        "rag_metadata": final_state.get("rag_metadata") or {},
        "evidence_distinction": evidence_distinction,
        "conflicts": final_state.get("conflicts") or [],
        "verification": verification,
        "analysis": analysis,
        "report": final_state.get("report") or {},
        "agent_trace": final_state.get("agent_trace") or [],
        "error": final_state.get("error") or "",
    }
