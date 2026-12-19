from types import SimpleNamespace
from unittest.mock import patch

import pytest

from app import vector_store


def test_hybrid_search_reranks_balance_sheet_section_and_suppresses_boilerplate(
    monkeypatch,
):
    semantic_results = [
        SimpleNamespace(
            id=1,
            score=0.92,
            payload={
                "chunk_id": 1,
                "document_id": 10,
                "chunk_index": 0,
                "text": "Table of Contents. Current assets overview.",
            },
        ),
        SimpleNamespace(
            id=2,
            score=0.90,
            payload={
                "chunk_id": 2,
                "document_id": 10,
                "chunk_index": 1,
                "text": (
                    "CONSOLIDATED BALANCE SHEETS Section: Non-current Assets "
                    "Marketable securities: $80,213"
                ),
            },
        ),
        SimpleNamespace(
            id=3,
            score=0.88,
            payload={
                "chunk_id": 3,
                "document_id": 10,
                "chunk_index": 2,
                "text": (
                    "CONSOLIDATED BALANCE SHEETS Fiscal years: FY2025 | FY2024 "
                    "Section: Current Assets Cash and cash equivalents $35,934"
                ),
            },
        ),
    ]

    monkeypatch.setattr(
        vector_store,
        "search_embeddings",
        lambda **kwargs: semantic_results,
    )
    monkeypatch.setattr(
        vector_store,
        "search_keyword_chunks",
        lambda query, limit, allowed_document_ids=None: [],
    )
    monkeypatch.setattr(
        vector_store,
        "get_chunk_metadata",
        lambda ids: {},
    )

    results = vector_store.hybrid_search(
        "What were current assets in FY2025?",
        limit=3,
    )

    assert results[0]["chunk_id"] == 3
    assert results[-1]["chunk_id"] == 1


def test_hybrid_search_deduplicates_identical_text(monkeypatch):
    semantic_results = [
        SimpleNamespace(
            id=1,
            score=0.92,
            payload={
                "chunk_id": 1,
                "document_id": 10,
                "chunk_index": 0,
                "text": "Revenue was $100 million in FY2025.",
            },
        ),
        SimpleNamespace(
            id=2,
            score=0.91,
            payload={
                "chunk_id": 2,
                "document_id": 11,
                "chunk_index": 0,
                "text": "  Revenue   was $100 million in FY2025. ",
            },
        ),
    ]

    monkeypatch.setattr(
        vector_store,
        "search_embeddings",
        lambda **kwargs: semantic_results,
    )
    monkeypatch.setattr(
        vector_store,
        "search_keyword_chunks",
        lambda query, limit, allowed_document_ids=None: [],
    )
    monkeypatch.setattr(
        vector_store,
        "get_chunk_metadata",
        lambda ids: {},
    )

    results = vector_store.hybrid_search("Revenue FY2025", limit=5)

    assert len(results) == 1
    assert results[0]["chunk_id"] == 1


def test_resolve_and_hybrid_search_filters_by_company():
    with (
        patch(
            "app.vector_store.resolve_financial_document_ids",
            return_value={"status": "resolved", "document_ids": [1967]},
        ) as mock_resolve,
        patch(
            "app.vector_store.hybrid_search",
            return_value=[{"chunk_id": 3339, "document_id": 1967}],
        ) as mock_search,
    ):
        result = vector_store.resolve_and_hybrid_search(
            query="What drove revenue?",
            company="Apple",
            periods=["FY2026"],
            limit=4,
        )

    mock_resolve.assert_called_once_with(
        company_name="Apple",
        periods=["FY2026"],
    )
    mock_search.assert_called_once_with(
        query="What drove revenue?",
        limit=4,
        allowed_document_ids=[1967],
    )
    assert result["allowed_document_ids"] == [1967]
    assert len(result["results"]) == 1


def test_resolve_and_hybrid_search_returns_empty_when_company_unresolved():
    with patch(
        "app.vector_store.resolve_financial_document_ids",
        return_value={"status": "not_found", "document_ids": []},
    ):
        result = vector_store.resolve_and_hybrid_search(
            query="What drove revenue?",
            company="UnknownCorp",
            limit=4,
        )

    assert result["results"] == []
    assert result["allowed_document_ids"] == []
