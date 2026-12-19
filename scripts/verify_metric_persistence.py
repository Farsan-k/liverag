
from decimal import Decimal
from hashlib import sha256
from uuid import uuid4

from app.crud import (
    create_financial_document,
    create_financial_metrics,
    get_financial_metrics,
)
from app.database import SessionLocal
from app.models import FinancialDocument, FinancialMetricRecord
from app.analysis.schemas import (
    FinancialMetric,
    FinancialEvidence,
    ReportingPeriod,
    SourceProvenance,
)
from sqlalchemy import delete


def main():
    test_hash = sha256(uuid4().bytes).hexdigest()
    financial_document_id = None

    try:
        # 1. Create a temporary financial document.
        document = create_financial_document(
            original_filename="finova_test_report.html",
            storage_path="financial_documents/sec/test_report.html",
            file_type="html",
            file_hash=test_hash,
            company="Apple",
            expected_cik="0000320193",
        )

        financial_document_id = document["id"]

        # 2. Create a standardized financial metric.
        metric = FinancialMetric(
            company="Apple",
            metric="Revenue",
            value=Decimal("391035000000.123456"),
            unit="USD",
            currency="USD",
            period=ReportingPeriod(
                label="FY 2025",
                period_type="duration",
                start_date="2024-09-29",
                end_date="2025-09-27",
            ),
            source=SourceProvenance(
                source_type="sec_xbrl",
                source_document_id=financial_document_id,
                filename="finova_test_report.html",
                fact_id="test-revenue-fact",
                context_ref="test-context",
            ),
            evidence=FinancialEvidence(
                text="Test revenue evidence",
                original_label="Revenue",
                extraction_method="integration_test",
                metadata={"test": True},
            ),
            dimensions={},
            confidence=0.99,
        )

        # 3. Persist the metric.
        saved_metrics = create_financial_metrics(
            source_document_id=financial_document_id,
            metrics=[metric],
        )

        assert len(saved_metrics) == 1

        # 4. Retrieve the metric from PostgreSQL.
        retrieved_metrics = get_financial_metrics(
            company="Apple",
            metric="Revenue",
            source_document_id=financial_document_id,
        )

        assert len(retrieved_metrics) == 1

        retrieved = retrieved_metrics[0]

        # 5. Verify financial precision.
        assert Decimal(str(retrieved["value"])) == Decimal(
            "391035000000.123456"
        )

        # 6. Verify provenance and evidence.
        assert retrieved["source_type"] == "sec_xbrl"
        assert retrieved["provenance"]["fact_id"] == "test-revenue-fact"
        assert retrieved["evidence"]["extraction_method"] == "integration_test"

        print("PASS: Financial document created")
        print("PASS: Financial metric persisted")
        print("PASS: Metric retrieved from PostgreSQL")
        print("PASS: Decimal precision preserved")
        print("PASS: Provenance and evidence preserved")
        print(f"Financial document ID: {financial_document_id}")
        print(f"Retrieved Revenue: {retrieved['value']} USD")

    finally:
        # 7. Clean up temporary database records.
        if financial_document_id is not None:
            with SessionLocal.begin() as session:
                session.execute(
                    delete(FinancialMetricRecord).where(
                        FinancialMetricRecord.source_document_id
                        == financial_document_id
                    )
                )

                session.execute(
                    delete(FinancialDocument).where(
                        FinancialDocument.id == financial_document_id
                    )
                )

            print("PASS: Temporary test records cleaned up")


if __name__ == "__main__":
    main()
