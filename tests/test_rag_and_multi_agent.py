from __future__ import annotations

from unittest.mock import patch

import pytest

from app.agents.rag_pipeline import run_rag_pipeline
from app.agents.retrieval_agent import (
    detect_evidence_conflicts,
    filter_relevant_chunks,
)
from app.agents.verification_agent import verify_rag_answer
from app.graph.workflow import route_after_validation
from app.validation import FALLBACK_ANSWER


def test_run_rag_pipeline_input_validation():
    with pytest.raises(ValueError, match="Question cannot be empty"):
        run_rag_pipeline("   ")

    with pytest.raises(ValueError, match="Limit must be between 1 and 10"):
        run_rag_pipeline("What is Apple revenue?", limit=0)

    with pytest.raises(ValueError, match="max_retries must be between 0 and 3"):
        run_rag_pipeline("What is Apple revenue?", max_retries=5)


def test_filter_relevant_chunks_removes_low_relevance_and_duplicates():
    chunks = [
        {
            "chunk_id": 1,
            "document_id": 10,
            "text": "Apple revenue reached $416.16 billion in FY2025.",
            "rrf_score": 0.03,
            "rerank_score": 2.4,
        },
        {
            "chunk_id": 2,
            "document_id": 10,
            "text": "Apple revenue reached $416.16 billion in FY2025.",
            "rrf_score": 0.02,
            "rerank_score": 2.1,
        },
        {
            "chunk_id": 3,
            "document_id": 11,
            "text": "Forward-looking statements safe harbor boilerplate.",
            "rrf_score": 0.001,
            "rerank_score": -1.5,
        },
    ]

    filtered = filter_relevant_chunks(
        "What was Apple revenue in FY2025?",
        chunks,
        max_chunks=5,
        min_score=0.0,
    )

    assert len(filtered) == 1
    assert filtered[0]["chunk_id"] == 1


def test_detect_evidence_conflicts_flags_divergent_values():
    structured_evidence = [
        {
            "company": "Apple",
            "metric": "Revenue",
            "period": {"fiscal_year": 2025, "fiscal_period": "FY"},
            "value": "416161000000",
            "unit": "USD",
            "source_document_id": 1,
        },
        {
            "company": "Apple",
            "metric": "Revenue",
            "period": {"fiscal_year": 2025, "fiscal_period": "FY"},
            "value": "399000000000",
            "unit": "USD",
            "source_document_id": 2,
        },
    ]

    conflicts = detect_evidence_conflicts(structured_evidence)
    assert len(conflicts) == 1
    assert conflicts[0]["metric"] == "Revenue"
    assert conflicts[0]["period"]["fiscal_year"] == 2025


def test_verify_rag_answer_rejects_ungrounded_numbers():
    context = "Apple net sales in FY2025 totaled $416.16 billion."

    good = verify_rag_answer(
        question="What was Apple revenue in 2025?",
        answer="Apple net sales in FY2025 were $416.16 billion.",
        context=context,
    )
    assert good["verified"] is True

    bad = verify_rag_answer(
        question="What was Apple revenue in 2025?",
        answer="Apple net sales in FY2025 were $999.99 billion.",
        context=context,
    )
    assert bad["verified"] is False
    assert bad["errors"]


def test_route_after_validation_bounded_retry():
    assert (
        route_after_validation(
            {"is_sufficient": False, "retry_count": 0, "max_retries": 2}
        )
        == "retry_retrieve"
    )
    assert (
        route_after_validation(
            {"is_sufficient": False, "retry_count": 2, "max_retries": 2}
        )
        == "end"
    )
    assert (
        route_after_validation(
            {"is_sufficient": True, "retry_count": 1, "max_retries": 2}
        )
        == "generate_answer"
    )


def test_run_rag_pipeline_descriptive_verified_flow():
    from app.agents.research_agent import ResearchPlan

    plan = ResearchPlan(
        company="Apple",
        companies=["Apple"],
        metrics=["Revenue"],
        periods=["FY2025"],
        intent="descriptive",
        requires_calculation=False,
    )
    retrieved_chunks = [
        {
            "chunk_id": 101,
            "document_id": 5,
            "text": "In 2025, Apple Services segment revenue expansion and custom silicon roadmap remained core strategic priorities.",
            "semantic_score": 0.85,
            "keyword_score": 0.90,
            "rrf_score": 0.04,
            "rerank_score": 3.2,
        }
    ]
    structured_response = {
        "status": "ok",
        "limitations": [],
        "records": [
            {
                "company": "Apple",
                "metric": "Revenue",
                "value": "416161000000",
                "unit": "USD",
                "period": {"fiscal_year": 2025, "fiscal_period": "FY"},
                "source_document_id": 5,
            }
        ],
    }

    with (
        patch(
            "app.graph.nodes.create_research_plan",
            return_value=plan,
        ),
        patch(
            "app.graph.nodes.resolve_financial_document_ids",
            return_value={
                "status": "resolved",
                "document_ids": [5],
                "company": "Apple",
                "message": "Resolved.",
            },
        ),
        patch(
            "app.graph.nodes.hybrid_search",
            return_value=retrieved_chunks,
        ),
        patch(
            "app.graph.nodes.retrieve_structured_evidence",
            return_value=structured_response,
        ),
        patch(
            "app.graph.nodes.generate_answer",
            return_value="In 2025, Apple Services segment revenue expansion and custom silicon roadmap remained core strategic priorities.",
        ),
    ):
        result = run_rag_pipeline(
            "Explain Apple strategic priorities in 2025.",
            limit=3,
            max_retries=1,
        )

    assert "Services segment revenue expansion" in result["answer"]
    assert result["verification"]["verified"] is True
    assert result["evidence_distinction"]["narrative_sources_count"] >= 1
    assert result["evidence_distinction"]["structured_metrics_count"] >= 1
    assert result["report"]["intent"] == "descriptive"
    agents_executed = [step["agent"] for step in result["agent_trace"]]
    assert "research_agent" in agents_executed
    assert "retrieval_agent" in agents_executed
    assert "evidence_validator" in agents_executed
    assert "report_agent" in agents_executed


def test_run_rag_pipeline_calculation_five_agent_flow():
    from app.agents.research_agent import ResearchPlan

    plan = ResearchPlan(
        company="Apple",
        companies=["Apple"],
        metrics=["Net Profit Margin"],
        periods=["FY2025"],
        intent="calculation",
        requires_calculation=True,
    )
    analysis_payload = {
        "mode": "calculation",
        "facts": [
            {
                "metric": "Net Income",
                "status": "resolved",
                "value": {"value": "100", "currency": "USD", "unit": "USD"},
                "reporting_period": {"fiscal_year": 2025, "fiscal_period": "FY", "period_type": "duration"},
                "provenance": {"source_document_id": 5},
            },
            {
                "metric": "Revenue",
                "status": "resolved",
                "value": {"value": "400", "currency": "USD", "unit": "USD"},
                "reporting_period": {"fiscal_year": 2025, "fiscal_period": "FY", "period_type": "duration"},
                "provenance": {"source_document_id": 5},
            },
        ],
        "calculations": [
            {
                "metric": "Net Profit Margin",
                "status": "calculated",
                "value": "25.0",
                "unit": "%",
                "formula": "(Net Income / Revenue) × 100",
                "inputs": [
                    {
                        "company": "Apple",
                        "metric": "Net Income",
                        "value": "100",
                        "currency": "USD",
                        "unit": "USD",
                        "period": {"fiscal_year": 2025, "fiscal_period": "FY", "period_type": "duration"},
                        "source": {"source_type": "financial_metric", "source_document_id": 5},
                        "evidence": {"fact_id": "ni-2025"},
                    },
                    {
                        "company": "Apple",
                        "metric": "Revenue",
                        "value": "400",
                        "currency": "USD",
                        "unit": "USD",
                        "period": {"fiscal_year": 2025, "fiscal_period": "FY", "period_type": "duration"},
                        "source": {"source_type": "financial_metric", "source_document_id": 5},
                        "evidence": {"fact_id": "rev-2025"},
                    },
                ],
                "period": {"fiscal_year": 2025, "fiscal_period": "FY", "period_type": "duration"},
            }
        ],
        "limitations": [],
    }

    with (
        patch("app.graph.nodes.create_research_plan", return_value=plan),
        patch(
            "app.graph.nodes.hybrid_search",
            return_value=[
                {
                    "chunk_id": 102,
                    "document_id": 5,
                    "text": "Apple generated $400 revenue and $100 net income in FY2025.",
                    "semantic_score": 0.9,
                    "keyword_score": 0.8,
                    "rrf_score": 0.04,
                    "rerank_score": 3.0,
                }
            ],
        ),
        patch("app.graph.nodes.analyze_research_plan", return_value=analysis_payload),
    ):
        result = run_rag_pipeline(
            "Calculate Apple net profit margin in FY2025",
            limit=3,
            max_retries=1,
        )

    assert result["verification"]["verified"] is True
    assert result["evidence_distinction"]["calculated_results_count"] == 1
    assert "25" in result["answer"]
    agents_executed = [step["agent"] for step in result["agent_trace"]]
    assert agents_executed == [
        "research_agent",
        "retrieval_agent",
        "analysis_agent",
        "verification_agent",
        "report_agent",
    ]


def test_run_rag_pipeline_bounded_retry_on_insufficient_evidence():
    with (
        patch(
            "app.graph.nodes.resolve_financial_document_ids",
            return_value={
                "status": "resolved",
                "document_ids": [99],
                "company": "Contoso",
                "message": "Resolved.",
            },
        ),
        patch(
            "app.graph.nodes.hybrid_search",
            return_value=[],
        ) as mock_search,
        patch(
            "app.graph.nodes.retrieve_structured_evidence",
            return_value=[],
        ),
    ):
        result = run_rag_pipeline(
            "What operational risks did Contoso disclose in 2024?",
            limit=3,
            max_retries=1,
        )

    # Initial attempt + 1 bounded retry = at least 2 calls, terminated safely.
    assert mock_search.call_count >= 2
    assert result["answer"] == FALLBACK_ANSWER
    assert result["sources"] == []
