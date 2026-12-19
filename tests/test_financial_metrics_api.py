
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.main import app


client = TestClient(app)


@patch("app.main.get_financial_metrics")
def test_get_all_financial_metrics(mock_get):
    mock_get.return_value = [
        {
            "id": 1,
            "company": "Apple Inc.",
            "metric": "Revenue",
            "value": 355533000000,
            "currency": "USD",
        }
    ]

    response = client.get("/financial-metrics")

    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["metric"] == "Revenue"


@patch("app.main.get_financial_metrics")
def test_filter_financial_metrics_by_company(mock_get):
    mock_get.return_value = []

    response = client.get(
        "/financial-metrics",
        params={"company": "Apple Inc."},
    )

    assert response.status_code == 200
    assert response.json() == []
    mock_get.assert_called_once_with(
        company="Apple Inc.",
        metric=None,
        source_document_id=None,
        company_id=None,
    )


@patch("app.main.get_financial_metrics")
def test_filter_financial_metrics_by_company_id(mock_get):
    mock_get.return_value = []

    response = client.get(
        "/financial-metrics",
        params={"company_id": 1},
    )

    assert response.status_code == 200
    mock_get.assert_called_once_with(
        company=None,
        metric=None,
        source_document_id=None,
        company_id=1,
    )


@patch("app.main.get_financial_metrics")
def test_filter_financial_metrics_by_multiple_filters(mock_get):
    mock_get.return_value = []

    response = client.get(
        "/financial-metrics",
        params={
            "company": "Apple Inc.",
            "metric": "Revenue",
            "source_document_id": 4,
        },
    )

    assert response.status_code == 200
    mock_get.assert_called_once_with(
        company="Apple Inc.",
        metric="Revenue",
        source_document_id=4,
        company_id=None,
    )


@patch("app.main.get_financial_metrics")
def test_reject_company_and_company_id_together(mock_get):
    mock_get.side_effect = ValueError(
        "Provide company_id or company, not both."
    )

    response = client.get(
        "/financial-metrics",
        params={
            "company": "Apple Inc.",
            "company_id": 1,
        },
    )

    assert response.status_code == 400
    assert response.json()["detail"] == (
        "Provide company_id or company, not both."
    )
