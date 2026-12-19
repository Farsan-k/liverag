from unittest.mock import patch

from fastapi.testclient import TestClient

from app.main import app


client = TestClient(app)


def test_search_api_returns_retrieved_chunks():
    fake_results = [
        {
            "chunk_id": 101,
            "document_id": 10,
            "text": "Revenue increased during the reporting period.",
            "semantic_score": 0.85,
            "keyword_score": 0.02,
            "rrf_score": 0.04,
            "rerank_score": 0.05,
        },
        {
            "chunk_id": 102,
            "document_id": 20,
            "text": "Operating income increased.",
            "semantic_score": 0.72,
            "keyword_score": 0.01,
            "rrf_score": 0.03,
            "rerank_score": 0.03,
        },
    ]

    with patch(
        "app.main.hybrid_search",
        return_value=fake_results,
    ) as mock_search:
        response = client.post(
            "/search",
            json={
                "query": "revenue performance",
                "limit": 5,
            },
        )

    assert response.status_code == 200

    data = response.json()

    assert data["query"] == "revenue performance"
    assert len(data["results"]) == 2

    assert data["results"][0] == fake_results[0]
    assert data["results"][1] == fake_results[1]

    mock_search.assert_called_once_with(
        query="revenue performance",
        limit=5,
    )


def test_search_api_returns_empty_results():
    with patch(
        "app.main.hybrid_search",
        return_value=[],
    ):
        response = client.post(
            "/search",
            json={"query": "unknown financial information", "limit": 5},
        )

    assert response.status_code == 200
    assert response.json()["results"] == []


def test_search_api_rejects_empty_query():
    response = client.post(
        "/search",
        json={"query": "   ", "limit": 5},
    )

    assert response.status_code == 400


def test_search_api_rejects_invalid_limit():
    response = client.post(
        "/search",
        json={"query": "revenue", "limit": 11},
    )

    assert response.status_code == 400