from __future__ import annotations

from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient

from app.main import app


client = TestClient(app)


def test_list_and_get_financial_document_endpoints():
    sample_doc = {
        "id": 42,
        "company": "Apple",
        "document_type": "10-Q",
        "filing_period": "Q3 FY2026",
        "fiscal_year": 2026,
        "fiscal_period": "Q3",
        "upload_status": "completed",
        "extraction_status": "completed",
        "metrics_extraction_status": "completed",
        "narrative_indexing_status": "completed",
        "document_id": 99,
        "statement_validation_report": {"overall_status": "passed"},
    }

    with (
        patch("app.main.get_all_financial_documents", return_value=[sample_doc]),
        patch("app.main.get_financial_document", side_effect=lambda doc_id: sample_doc if doc_id == 42 else None),
    ):
        list_resp = client.get("/financial-documents")
        assert list_resp.status_code == 200
        assert len(list_resp.json()["financial_documents"]) == 1
        assert list_resp.json()["financial_documents"][0]["id"] == 42

        detail_resp = client.get("/financial-documents/42")
        assert detail_resp.status_code == 200
        assert detail_resp.json()["company"] == "Apple"

        missing_resp = client.get("/financial-documents/999")
        assert missing_resp.status_code == 404

        status_resp = client.get("/financial-documents/42/status")
        assert status_resp.status_code == 200
        assert status_resp.json()["metrics_extraction_status"] == "completed"
        assert status_resp.json()["document_id"] == 99

        missing_status = client.get("/financial-documents/999/status")
        assert missing_status.status_code == 404


def test_extract_metrics_and_delete_financial_document_endpoints():
    sample_doc = {
        "id": 7,
        "company": "Apple",
        "extraction_status": "pending",
        "metrics_extraction_status": "pending",
        "narrative_indexing_status": "pending",
        "document_id": 15,
    }
    sample_metrics = [
        {"id": 1, "company": "Apple", "metric": "Revenue", "value": "97000000000", "unit": "USD"}
    ]

    with (
        patch("app.main.get_financial_document", side_effect=lambda doc_id: sample_doc if doc_id == 7 else None),
        patch(
            "app.main.process_financial_document",
            return_value={"financial_document_id": 7, "metrics_status": "completed"},
        ),
        patch("app.main.get_financial_metrics", return_value=sample_metrics),
        patch(
            "app.main.delete_financial_document",
            side_effect=lambda doc_id: {"financial_document_id": 7, "document_id": 15, "storage_path": "fin/a.pdf"}
            if doc_id == 7
            else None,
        ),
        patch("app.main.delete_document_embeddings") as mock_del_emb,
        patch("app.main.get_storage_service") as mock_storage_factory,
    ):
        mock_storage = MagicMock()
        mock_storage_factory.return_value = mock_storage

        extract_resp = client.post("/financial-documents/7/extract")
        assert extract_resp.status_code == 200
        assert extract_resp.json()["metrics_status"] == "completed"

        extract_missing = client.post("/financial-documents/999/extract")
        assert extract_missing.status_code == 404

        metrics_resp = client.get("/financial-documents/7/metrics")
        assert metrics_resp.status_code == 200
        assert metrics_resp.json()["count"] == 1

        del_resp = client.delete("/financial-documents/7")
        assert del_resp.status_code == 204
        mock_del_emb.assert_called_once_with(15)
        mock_storage.delete_file.assert_called_once_with("fin/a.pdf")

        del_missing = client.delete("/financial-documents/999")
        assert del_missing.status_code == 404


def test_search_with_filters_uses_resolution():
    mock_resolved = {
        "results": [
            {
                "chunk_id": 11,
                "document_id": 5,
                "text": "Apple Q3 revenue increased.",
                "semantic_score": 0.8,
                "keyword_score": 0.7,
                "rrf_score": 0.03,
                "rerank_score": 1.8,
            }
        ],
        "resolution_status": "resolved",
        "resolved_document_ids": [5],
        "message": "Resolved 1 document(s).",
    }

    with patch("app.main.resolve_and_hybrid_search", return_value=mock_resolved) as mock_fn:
        resp = client.post(
            "/search",
            json={"query": "Apple revenue", "limit": 5, "company": "Apple", "periods": ["2025"]},
        )

    assert resp.status_code == 200
    body = resp.json()
    assert body["resolution"]["resolution_status"] == "resolved"
    assert len(body["results"]) == 1
    mock_fn.assert_called_once_with(
        query="Apple revenue",
        limit=5,
        company="Apple",
        periods=["2025"],
        allowed_document_ids=None,
    )


def test_research_and_workflow_endpoints():
    mock_output = {
        "question": "What was Apple revenue in 2025?",
        "answer": "Apple revenue in FY2025 was $416.16 billion.",
        "sources": [],
        "research_plan": {"intent": "fact_lookup"},
        "rag_metadata": {},
        "evidence_distinction": {"structured_metrics_count": 1},
        "conflicts": [],
        "verification": {"verified": True, "errors": []},
        "analysis": {"status": "ok"},
        "report": {"report_type": "fact_lookup"},
        "agent_trace": [{"agent": "research_agent", "status": "completed"}],
        "error": "",
    }

    with patch("app.main.run_rag_pipeline", return_value=mock_output) as mock_pipe:
        r1 = client.post(
            "/research/ask",
            json={"question": "What was Apple revenue in 2025?", "limit": 5, "max_retries": 1},
        )
        r2 = client.post(
            "/workflows/research",
            json={"question": "What was Apple revenue in 2025?", "limit": 5, "max_retries": 1},
        )

    assert r1.status_code == 200
    assert r2.status_code == 200
    assert r1.json()["verification"]["verified"] is True
    assert r2.json()["report"]["report_type"] == "fact_lookup"
    assert mock_pipe.call_count == 2

    bad = client.post("/workflows/research", json={"question": "   ", "limit": 5})
    assert bad.status_code == 400


def test_financial_analysis_endpoints_and_validation():
    with (
        patch("app.main.get_company_financial_overview", return_value={"company": "Apple", "status": "ok"}),
        patch("app.main.analyze_income_statement", return_value={"company": "Apple", "metrics": {}}),
        patch("app.main.analyze_balance_sheet", return_value={"company": "Apple", "metrics": {}}),
        patch("app.main.analyze_cash_flow", return_value={"company": "Apple", "metrics": {}}),
        patch("app.main.analyze_financial_ratios", return_value={"company": "Apple", "ratios": {}}),
        patch("app.main.analyze_segments", return_value={"company": "Apple", "segments": []}),
        patch("app.main.compare_periods", return_value={"company": "Apple", "metric": "Revenue"}),
        patch("app.main.compare_companies", return_value={"companies": ["Apple", "Microsoft"]}),
    ):
        assert client.get("/financial-analysis/Apple/overview").status_code == 200
        assert client.get("/financial-analysis/Apple/income-statement?fiscal_year=2025").status_code == 200
        assert client.get("/financial-analysis/Apple/balance-sheet").status_code == 200
        assert client.get("/financial-analysis/Apple/cash-flow").status_code == 200
        assert client.get("/financial-analysis/Apple/ratios").status_code == 200
        assert client.get("/financial-analysis/Apple/segments?metric=Revenue").status_code == 200
        assert (
            client.post(
                "/financial-analysis/compare-periods",
                json={"company": "Apple", "metric": "Revenue"},
            ).status_code
            == 200
        )
        assert (
            client.post(
                "/financial-analysis/compare-companies",
                json={"companies": ["Apple", "Microsoft"], "metrics": ["Revenue"]},
            ).status_code
            == 200
        )

    with patch(
        "app.main.get_company_financial_overview",
        return_value={"status": "not_found", "message": "No financial data found."},
    ):
        assert client.get("/financial-analysis/UnknownCo/overview").status_code == 404

    assert (
        client.post(
            "/financial-analysis/compare-companies",
            json={"companies": [], "metrics": ["Revenue"]},
        ).status_code
        == 422
    )
    assert (
        client.post(
            "/financial-analysis/compare-periods",
            json={"company": "  ", "metric": "Revenue"},
        ).status_code
        == 400
    )
