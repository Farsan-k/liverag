
from unittest.mock import patch

from app.agents.research_agent import ResearchPlan
from app.graph.nodes import retrieve_node, validate_evidence_node
from app.graph.workflow import (
    research_graph,
    route_after_research,
    route_after_retrieval,
    route_after_validation,
    route_after_analysis,
    route_after_verification,
)
from app.validation import FALLBACK_ANSWER


# ---------------------------------------------------------
# TEST HELPERS
# ---------------------------------------------------------

def make_result(
    text,
    chunk_id=101,
    rrf_score=0.04,
    rerank_score=0.04,
    document_id=55,
    chunk_index=0,
    semantic_rank=1,
    keyword_rank=2,
    semantic_score=0.85,
    page_number=2,
):
    """Create a mock hybrid-search result."""

    return {
        "chunk_id": chunk_id,
        "document_id": document_id,
        "chunk_index": chunk_index,
        "text": text,
        "rrf_score": rrf_score,
        "rerank_score": rerank_score,
        "semantic_rank": semantic_rank,
        "keyword_rank": keyword_rank,
        "semantic_score": semantic_score,
        "page_number": page_number,
    }


def mock_research_plan(question):
    """Return a predictable research plan for graph tests."""

    return ResearchPlan(
        company="Test Company",
        metrics=["Revenue"],
        periods=["FY2025"],
        analysis_type="general_analysis",
        requires_calculation=False,
        search_requirements=[
            "Test Company FY2025 Revenue",
        ],
    )


def mock_document_resolution(*args, **kwargs):
    """Return a resolved document for isolated graph tests."""

    return {
        "status": "resolved",
        "document_ids": [55],
    }


# ---------------------------------------------------------
# GRAPH WORKFLOW TESTS
# ---------------------------------------------------------

def test_graph_rejects_wrong_fiscal_year():

    evidence = "Revenue was 500000 rupees in FY2025."

    search_results = [
        make_result(text=evidence),
    ]

    with (
        patch(
            "app.graph.nodes.create_research_plan",
            side_effect=mock_research_plan,
        ),
        patch(
            "app.graph.nodes.generate_retrieval_queries",
            return_value=[],
        ),
        patch(
            "app.graph.nodes.resolve_financial_document_ids",
            side_effect=mock_document_resolution,
        ),
        patch(
            "app.graph.nodes.hybrid_search",
            return_value=search_results,
        ),
        patch(
            "app.graph.nodes.generate_answer",
        ) as mock_generate,
    ):

        result = research_graph.invoke({
            "question": "What was revenue in FY2099?",
            "limit": 3,
        })

    assert result["is_sufficient"] is False
    assert result["answer"] == FALLBACK_ANSWER
    assert result["sources"] == []

    mock_generate.assert_not_called()


def test_graph_generates_answer_for_matching_evidence():

    evidence = "Revenue was 500000 rupees in FY2025."

    expected_answer = (
        "Revenue was 500000 rupees in FY2025."
    )

    search_results = [
        make_result(text=evidence),
    ]

    with (
        patch(
            "app.graph.nodes.create_research_plan",
            side_effect=mock_research_plan,
        ),
        patch(
            "app.graph.nodes.generate_retrieval_queries",
            return_value=[],
        ),
        patch(
            "app.graph.nodes.resolve_financial_document_ids",
            side_effect=mock_document_resolution,
        ),
        patch(
            "app.graph.nodes.hybrid_search",
            return_value=search_results,
        ),
        patch(
            "app.graph.nodes.generate_answer",
            return_value=expected_answer,
        ) as mock_generate,
    ):

        result = research_graph.invoke({
            "question": "What was revenue in FY2025?",
            "limit": 3,
        })

    # DEBUG OUTPUT
    print("\n========== DEBUG GRAPH RESULT ==========")
    print("ANSWER:", result.get("answer"))
    print("IS SUFFICIENT:", result.get("is_sufficient"))
    print("SOURCES:", result.get("sources"))
    print("ERROR:", result.get("error"))
    print("RESEARCH PLAN:", result.get("research_plan"))
    print("CONTEXT:", result.get("context"))
    print("========================================")

    assert result["is_sufficient"] is True
    assert result["answer"] == expected_answer
    assert len(result["sources"]) == 1

    mock_generate.assert_called_once()


def test_graph_stops_when_research_planning_fails():

    with patch(
        "app.graph.nodes.create_research_plan",
        side_effect=RuntimeError("Ollama unavailable"),
    ):

        result = research_graph.invoke({
            "question": "What was Apple's revenue?",
            "limit": 3,
        })

    assert result["answer"] == FALLBACK_ANSWER
    assert result["sources"] == []
    assert "Research planning failed" in result["error"]


# ---------------------------------------------------------
# RETRIEVAL AGENT TESTS
# ---------------------------------------------------------

def test_retrieval_uses_research_search_requirements():

    search_requirements = [
        "Apple FY2024 Revenue",
        "Apple FY2025 Revenue",
    ]

    state = {
        "question": "Compare Apple's revenue.",
        "limit": 3,
        "research_plan": {
            "search_requirements": search_requirements,
        },
    }

    with patch(
        "app.graph.nodes.hybrid_search",
        return_value=[],
    ) as mock_search:

        result = retrieve_node(state)

    # Original question + two research requirements.
    assert mock_search.call_count == 3

    called_queries = [
        item.kwargs["query"]
        for item in mock_search.call_args_list
    ]

    assert called_queries == [
        "Compare Apple's revenue.",
        "Apple FY2024 Revenue",
        "Apple FY2025 Revenue",
    ]

    for search_call in mock_search.call_args_list:

        assert search_call.kwargs["limit"] == 10
        assert search_call.kwargs["allowed_document_ids"] is None

    assert result["retrieved_chunks"] == []
    assert result["context"] == ""
    assert result["sources"] == []


def test_retrieval_removes_duplicate_chunks():

    state = {
        "question": "Compare Apple's revenue.",
        "limit": 3,
        "research_plan": {
            "search_requirements": [
                "Apple FY2024 Revenue",
                "Apple FY2025 Revenue",
            ],
        },
    }

    first_result = make_result(
        text="Apple revenue was 100 billion USD.",
        chunk_id=101,
        rrf_score=0.04,
        rerank_score=0.03,
    )

    better_result = make_result(
        text="Apple revenue was 100 billion USD.",
        chunk_id=101,
        rrf_score=0.04,
        rerank_score=0.05,
    )

    second_chunk = make_result(
        text="Apple revenue was 120 billion USD.",
        chunk_id=102,
        rrf_score=0.04,
        rerank_score=0.04,
        chunk_index=1,
    )

    with patch(
        "app.graph.nodes.hybrid_search",
        side_effect=[
            [],
            [first_result, second_chunk],
            [better_result],
        ],
    ):

        result = retrieve_node(state)

    assert len(result["retrieved_chunks"]) == 2

    retrieved_ids = [
        chunk["chunk_id"]
        for chunk in result["retrieved_chunks"]
    ]

    assert retrieved_ids == [101, 102]

    assert (
        result["retrieved_chunks"][0]["multi_query_score"]
        == 0.08
    )


def test_retrieval_falls_back_to_original_question():

    question = "What was Apple's revenue?"

    state = {
        "question": question,
        "limit": 3,
        "research_plan": {
            "search_requirements": [],
        },
    }

    with patch(
        "app.graph.nodes.hybrid_search",
        return_value=[],
    ) as mock_search:

        retrieve_node(state)

    mock_search.assert_called_once_with(
        query=question,
        limit=10,
        allowed_document_ids=None,
    )


def test_retrieval_falls_back_when_research_plan_is_missing():

    question = "What was Microsoft's revenue?"

    state = {
        "question": question,
        "limit": 3,
    }

    with patch(
        "app.graph.nodes.hybrid_search",
        return_value=[],
    ) as mock_search:

        retrieve_node(state)

    mock_search.assert_called_once_with(
        query=question,
        limit=10,
        allowed_document_ids=None,
    )


def test_retrieval_respects_limit_after_merging_results():

    state = {
        "question": "Compare Apple's revenue.",
        "limit": 2,
        "research_plan": {
            "search_requirements": [
                "Apple FY2024 Revenue",
                "Apple FY2025 Revenue",
            ],
        },
    }

    first_results = [
        make_result(
            "Revenue was 100 billion.",
            chunk_id=101,
            rrf_score=0.04,
            rerank_score=0.03,
        ),
        make_result(
            "Revenue was 110 billion.",
            chunk_id=102,
            rrf_score=0.04,
            rerank_score=0.05,
        ),
    ]

    second_results = [
        make_result(
            "Revenue was 120 billion.",
            chunk_id=103,
            rrf_score=0.04,
            rerank_score=0.06,
        ),
        make_result(
            "Revenue was 130 billion.",
            chunk_id=104,
            rrf_score=0.04,
            rerank_score=0.04,
        ),
    ]

    with patch(
        "app.graph.nodes.hybrid_search",
        side_effect=[
            [],
            first_results,
            second_results,
        ],
    ):

        result = retrieve_node(state)

    assert len(result["retrieved_chunks"]) == 2

    retrieved_ids = [
        chunk["chunk_id"]
        for chunk in result["retrieved_chunks"]
    ]

    assert retrieved_ids == [103, 102]

    assert (
        result["retrieved_chunks"][0]["multi_query_score"]
        == 0.06
    )

    assert (
        result["retrieved_chunks"][1]["multi_query_score"]
        == 0.05
    )


# ---------------------------------------------------------
# RERANKING REGRESSION TEST
# ---------------------------------------------------------

def test_retrieval_uses_rerank_score_for_multi_query_ranking():

    state = {
        "question": "Compare Apple's revenue.",
        "limit": 2,
        "research_plan": {
            "search_requirements": [
                "Apple FY2024 Revenue",
                "Apple FY2025 Revenue",
            ],
        },
    }

    query_one_results = [
        make_result(
            "Chunk A: Apple revenue information.",
            chunk_id=101,
            rrf_score=0.04,
            rerank_score=0.03,
        ),
        make_result(
            "Chunk B: Apple revenue information.",
            chunk_id=102,
            rrf_score=0.035,
            rerank_score=0.04,
        ),
    ]

    query_two_results = [
        make_result(
            "Chunk A: Apple revenue information.",
            chunk_id=101,
            rrf_score=0.04,
            rerank_score=0.03,
        ),
        make_result(
            "Chunk B: Apple revenue information.",
            chunk_id=102,
            rrf_score=0.035,
            rerank_score=0.04,
        ),
    ]

    with patch(
        "app.graph.nodes.hybrid_search",
        side_effect=[
            [],
            query_one_results,
            query_two_results,
        ],
    ):

        result = retrieve_node(state)

    retrieved_chunks = result["retrieved_chunks"]

    assert len(retrieved_chunks) == 2

    assert retrieved_chunks[0]["chunk_id"] == 102
    assert retrieved_chunks[1]["chunk_id"] == 101

    assert retrieved_chunks[0]["multi_query_score"] == 0.08
    assert retrieved_chunks[1]["multi_query_score"] == 0.06

    assert retrieved_chunks[0]["rrf_score"] == 0.07
    assert retrieved_chunks[1]["rrf_score"] == 0.08


# ---------------------------------------------------------
# EVIDENCE VALIDATION TESTS
# ---------------------------------------------------------

def test_validate_evidence_rejects_metric_from_wrong_period():

    state = {
        "question": "What was the net income in FY2025?",
        "context": (
            "Revenue was $500 billion in FY2025. "
            "Net income was $100 billion in FY2024."
        ),
        "sources": [],
    }

    result = validate_evidence_node(state)

    assert result["is_sufficient"] is False


def test_validate_evidence_rejects_missing_category_amount():

    state = {
        "question": "What was Apple's iPhone revenue amount?",
        "context": (
            "Apple revenue was $100 billion in FY2025. "
            "iPhone sales contributed to the company's growth."
        ),
        "sources": [],
    }

    result = validate_evidence_node(state)

    assert result["is_sufficient"] is False



# ---------------------------------------------------------
# WORKFLOW ROUTING TESTS
# ---------------------------------------------------------

def test_route_after_research_fact_lookup():
    state = {
        "research_plan": {"intent": "fact_lookup"}
    }
    assert route_after_research(state) == "analysis"


def test_route_after_research_returns_end_on_error():
    state = {"error": "Research planning failed"}
    assert route_after_research(state) == "end"


def test_route_after_research_sends_other_intents_to_retrieval():
    state = {
        "research_plan": {"intent": "calculation"}
    }
    assert route_after_research(state) == "retrieve"


def test_route_after_retrieval_calculation():
    state = {
        "research_plan": {
            "intent": "calculation",
            "requires_calculation": True,
        }
    }
    assert route_after_retrieval(state) == "analysis"


def test_route_after_retrieval_descriptive():
    state = {
        "research_plan": {
            "intent": "descriptive",
            "requires_calculation": False,
        }
    }
    assert route_after_retrieval(state) == "structured_evidence"


def test_route_after_retrieval_default():
    state = {
        "research_plan": {
            "intent": "fact_lookup",
            "requires_calculation": False,
        }
    }
    assert route_after_retrieval(state) == "validate_evidence"


def test_route_after_validation_sufficient():
    assert route_after_validation({"is_sufficient": True}) == "generate_answer"


def test_route_after_validation_insufficient():
    assert route_after_validation({"is_sufficient": False}) == "end"


def test_route_after_analysis_fact_lookup():
    state = {
        "research_plan": {"intent": "fact_lookup"}
    }
    assert route_after_analysis(state) == "generate_answer"


def test_route_after_analysis_calculation():
    state = {
        "research_plan": {"intent": "calculation"}
    }
    assert route_after_analysis(state) == "verification"


def test_route_after_verification():
    assert route_after_verification({}) == "generate_answer"