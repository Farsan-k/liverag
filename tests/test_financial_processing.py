
from unittest.mock import patch

from app.financial_processing import process_financial_document


@patch("app.financial_processing.index_financial_document")
@patch("app.financial_processing.extract_financial_document")
@patch("app.financial_processing.get_financial_document")
def test_process_pdf_success(
    mock_get_document,
    mock_extract,
    mock_index,
):
    mock_get_document.return_value = {"file_type": "pdf"}

    result = process_financial_document(1)

    mock_extract.assert_called_once_with(1)
    mock_index.assert_called_once_with(1)

    assert result["metrics_extraction"] == "completed"
    assert result["narrative_indexing"] == "completed"


@patch("app.financial_processing.update_financial_document_narrative_status")
@patch("app.financial_processing.index_financial_document")
@patch("app.financial_processing.extract_financial_document")
@patch("app.financial_processing.get_financial_document")
def test_process_sec_document_skips_narrative(
    mock_get_document,
    mock_extract,
    mock_index,
    mock_update_status,
):
    mock_get_document.return_value = {"file_type": "html"}

    result = process_financial_document(2)

    mock_extract.assert_called_once_with(2)
    mock_index.assert_not_called()

    mock_update_status.assert_called_once_with(2, "skipped")

    assert result["metrics_extraction"] == "completed"
    assert result["narrative_indexing"] == "skipped"


@patch("app.financial_processing.index_financial_document")
@patch("app.financial_processing.extract_financial_document")
@patch("app.financial_processing.get_financial_document")
def test_narrative_runs_when_metrics_extraction_fails(
    mock_get_document,
    mock_extract,
    mock_index,
):
    mock_get_document.return_value = {"file_type": "pdf"}
    mock_extract.side_effect = RuntimeError("Metrics extraction failed")

    result = process_financial_document(3)

    mock_extract.assert_called_once_with(3)
    mock_index.assert_called_once_with(3)

    assert result["metrics_extraction"] == "failed"
    assert result["narrative_indexing"] == "completed"


@patch("app.financial_processing.index_financial_document")
@patch("app.financial_processing.extract_financial_document")
@patch("app.financial_processing.get_financial_document")
def test_metrics_remain_completed_when_narrative_fails(
    mock_get_document,
    mock_extract,
    mock_index,
):
    mock_get_document.return_value = {"file_type": "pdf"}
    mock_index.side_effect = RuntimeError("Narrative indexing failed")

    result = process_financial_document(4)

    mock_extract.assert_called_once_with(4)
    mock_index.assert_called_once_with(4)

    assert result["metrics_extraction"] == "completed"
    assert result["narrative_indexing"] == "failed"


@patch("app.financial_processing.get_financial_document")
def test_process_missing_document(mock_get_document):
    mock_get_document.return_value = None

    result = process_financial_document(999)

    assert result == {
        "financial_document_id": 999,
        "status": "not_found",
    }
