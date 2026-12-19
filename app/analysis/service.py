
from pathlib import Path
from datetime import date

from app.crud import (
    get_financial_document,
    update_financial_document_metrics_status,
    update_financial_document_statement_validation_report,
    create_financial_metrics,
)
from app.analysis.extraction import (
    ExtractionRequest,
    ExtractionResult,
)
from app.analysis.registry import create_default_registry
from app.analysis.statement_validation import validate_financial_statement
from app.storage.factory import get_storage_service


def extract_financial_document(
    financial_document_id: int,
    start_date: date | None = None,
    end_date: date | None = None,
) -> ExtractionResult:
    """
    Extract, validate and persist structured financial metrics.

    Workflow:
    1. Retrieve financial document metadata.
    2. Validate the stored file.
    3. Mark extraction as processing.
    4. Clear any previous validation report.
    5. Initialize the extractor registry.
    6. Build the extraction request.
    7. Execute extraction.
    8. Validate financial statement formulas.
    9. Save validation results to PostgreSQL and metadata.
    10. Persist extracted financial metrics.
    11. Mark extraction as completed.

    Formula validation failures generate warnings but do not
    discard extracted metrics or automatically fail extraction.
    """

    # Step 1: Retrieve document metadata.
    document = get_financial_document(financial_document_id)

    if document is None:
        raise ValueError(
            f"Financial document {financial_document_id} not found."
        )

    # Step 2: Validate stored file.
    storage = get_storage_service()
    storage_path = Path(document["storage_path"])

    if not storage.file_exists(str(storage_path)):
        update_financial_document_metrics_status(
            financial_document_id,
            "failed",
        )

        raise FileNotFoundError(
            f"Stored financial file not found: {storage_path}"
        )

    # Step 3: Mark extraction as processing.
    update_financial_document_metrics_status(
        financial_document_id,
        "processing",
    )

    try:
        # Step 4: Clear any previous validation report.
        update_financial_document_statement_validation_report(
            financial_document_id,
            None,
        )

        # Step 5: Initialize extractor registry.
        registry = create_default_registry()

        # Step 6: Build extraction request.
        request = ExtractionRequest(
            file_path=storage_path,
            company=document["company"],
            source_document_id=financial_document_id,
            expected_cik=document["expected_cik"],
            start_date=start_date,
            end_date=end_date,
        )

        # Step 7: Execute extraction.
        result = registry.extract(request)

        # Step 8: Validate financial statement formulas.
        validation_report = validate_financial_statement(
            result.metrics
        )

        validation_status = (
            "failed"
            if validation_report.failed > 0
            else "passed"
            if validation_report.passed > 0
            else "not_evaluated"
        )

        validation_data = {
            "status": validation_status,
            "passed": validation_report.passed,
            "failed": validation_report.failed,
            "skipped": len(validation_report.skipped_checks),
            "checks": [
                {
                    "name": check.name,
                    "fiscal_year": check.fiscal_year,
                    "status": check.status,
                    "calculated": str(check.calculated),
                    "reported": str(check.reported),
                    "difference": str(check.difference),
                }
                for check in validation_report.checks
            ],
            "skipped_checks": list(
                validation_report.skipped_checks
            ),
        }

        # Step 9: Store validation results in extraction metadata.
        result.metadata["statement_validation"] = validation_data

        # Persist the validation report in PostgreSQL.
        update_financial_document_statement_validation_report(
            financial_document_id,
            validation_data,
        )

        # Add warnings for failed formula checks.
        for check in validation_report.checks:
            if check.status == "FAIL":
                result.warnings.append(
                    f"Statement validation failed for "
                    f"FY{check.fiscal_year}: {check.name}. "
                    f"Calculated {check.calculated}, "
                    f"reported {check.reported}."
                )

        # Step 10: Persist extracted financial metrics.
        create_financial_metrics(
            source_document_id=financial_document_id,
            metrics=result.metrics,
        )

        # Step 11: Mark extraction as completed.
        update_financial_document_metrics_status(
            financial_document_id,
            "completed",
        )

        return result

    except Exception:
        # Mark extraction as failed if extraction or persistence fails.
        update_financial_document_metrics_status(
            financial_document_id,
            "failed",
        )

        raise
