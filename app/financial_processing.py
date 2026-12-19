
import logging

from app.analysis.service import extract_financial_document
from app.crud import (
    get_financial_document,
    update_financial_document_narrative_status,
)
from app.narrative.service import index_financial_document

logger = logging.getLogger(__name__)


def process_financial_document(financial_document_id: int) -> dict:
    """
    Process an uploaded financial document.

    Metrics extraction and narrative indexing are independent stages.
    A failure in one stage does not prevent the other from running.

    Returns extraction metrics count, warnings and statement
    validation results when extraction succeeds.
    """

    document = get_financial_document(financial_document_id)

    if document is None:
        logger.error(
            "Financial document %s was not found.",
            financial_document_id,
        )
        return {
            "financial_document_id": financial_document_id,
            "status": "not_found",
        }

    results = {
        "financial_document_id": financial_document_id,
        "metrics_extraction": "pending",
        "narrative_indexing": "pending",
        "extracted_metrics_count": 0,
        "warnings": [],
        "statement_validation": None,
    }

    # Stage 1: Extract structured financial metrics.
    try:
        extraction_result = extract_financial_document(
            financial_document_id
        )

        results["metrics_extraction"] = "completed"
        results["extracted_metrics_count"] = len(
            extraction_result.metrics
        )
        results["warnings"] = extraction_result.warnings
        results["statement_validation"] = (
            extraction_result.metadata.get(
                "statement_validation"
            )
        )

    except Exception:
        results["metrics_extraction"] = "failed"

        logger.exception(
            "Metrics extraction failed for financial document %s.",
            financial_document_id,
        )

    # Stage 2: Index PDF narrative content, or skip for non-PDF files.
    file_type = (document.get("file_type") or "").lower()

    if file_type == "pdf":
        try:
            index_financial_document(financial_document_id)
            results["narrative_indexing"] = "completed"

        except Exception:
            results["narrative_indexing"] = "failed"

            logger.exception(
                "Narrative indexing failed for financial document %s.",
                financial_document_id,
            )

    else:
        try:
            update_financial_document_narrative_status(
                financial_document_id,
                "skipped",
            )
            results["narrative_indexing"] = "skipped"

        except Exception:
            results["narrative_indexing"] = "failed"

            logger.exception(
                "Could not mark narrative indexing as skipped for "
                "financial document %s.",
                financial_document_id,
            )

    logger.info(
        "Financial document processing finished: %s",
        results,
    )

    return results
