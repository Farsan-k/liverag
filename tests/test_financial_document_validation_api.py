
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.main import app


client = TestClient(app)


@patch("app.main.get_financial_document")
def test_get_available_statement_validation_report(mock_get):
    report = {
        "status": "passed",
        "passed": 4,
        "failed": 0,
        "skipped": 2,
        "checks": [
            {
                "name": "accounting_equation",
                "fiscal_year": 2025,
                "status": "PASS",
                "calculated": "1000",
                "reported": "1000",
                "difference": "0",
            }
        ],
        "skipped_checks": ["missing_equity"],
    }

    mock_get.return_value = {
        "id": 1,
        "metrics_extraction_status": "completed",
        "statement_validation_report": report,
    }

    response = client.get(
        "/financial-documents/1/validation"
    )

    assert response.status_code == 200

    data = response.json()

    assert data["financial_document_id"] == 1
    assert data["metrics_extraction_status"] == "completed"
    assert data["report_status"] == "available"
    assert data["statement_validation_report"] == report

    mock_get.assert_called_once_with(1)


@patch("app.main.get_financial_document")
def test_validation_report_pending_during_processing(mock_get):
    mock_get.return_value = {
        "id": 2,
        "metrics_extraction_status": "processing",
        "statement_validation_report": None,
    }

    response = client.get(
        "/financial-documents/2/validation"
    )

    assert response.status_code == 200

    data = response.json()

    assert data["report_status"] == "pending"
    assert data["statement_validation_report"] is None


@patch("app.main.get_financial_document")
def test_validation_report_not_available_after_completed_extraction(
    mock_get,
):
    mock_get.return_value = {
        "id": 3,
        "metrics_extraction_status": "completed",
        "statement_validation_report": None,
    }

    response = client.get(
        "/financial-documents/3/validation"
    )

    assert response.status_code == 200

    data = response.json()

    assert data["report_status"] == "not_available"
    assert data["statement_validation_report"] is None


@patch("app.main.get_financial_document")
def test_validation_report_unavailable_after_extraction_failure(
    mock_get,
):
    mock_get.return_value = {
        "id": 4,
        "metrics_extraction_status": "failed",
        "statement_validation_report": None,
    }

    response = client.get(
        "/financial-documents/4/validation"
    )

    assert response.status_code == 200

    data = response.json()

    assert data["report_status"] == "unavailable"
    assert data["statement_validation_report"] is None


@patch("app.main.get_financial_document")
def test_validation_report_document_not_found(mock_get):
    mock_get.return_value = None

    response = client.get(
        "/financial-documents/999999/validation"
    )

    assert response.status_code == 404
    assert response.json()["detail"] == (
        "Financial document not found."
    )
