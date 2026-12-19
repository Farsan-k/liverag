
from pathlib import Path

from app.storage.service import store_financial_file
from app.analysis.service import extract_financial_document
from app.crud import get_financial_metrics


FILE_PATH = Path("data/raw/apple_2026_10k.xml")


def main():
    print("\n========== FINOVA AI: APPLE SEC INGESTION ==========")

    if not FILE_PATH.exists():
        raise FileNotFoundError(FILE_PATH)

    file_content = FILE_PATH.read_bytes()

    print("\n[1] Registering SEC filing...")

    stored = store_financial_file(
        file_content=file_content,
        original_filename=FILE_PATH.name,
        file_type="xml",
        category="sec",
        company="Apple Inc.",
        expected_cik="0000320193",
    )

    print("Storage result:", stored)

    document_id = stored.get("id")

    if document_id is None:
        raise RuntimeError(
            f"Could not identify financial document ID. "
            f"Returned keys: {list(stored.keys())}"
        )

    print("\nFinancial document ID:", document_id)
    print("Duplicate upload:", stored.get("duplicate"))

    print("\n[2] Extracting financial metrics...")

    result = extract_financial_document(
        financial_document_id=document_id
    )

    print("Source type:", result.source_type)
    print("Extracted metrics:", len(result.metrics))
    print("Warnings:", result.warnings)

    print("\n[3] Verifying PostgreSQL persistence...")

    records = get_financial_metrics(
        source_document_id=document_id
    )

    print("Persisted metrics:", len(records))

    print("\n========== REVENUE AND NET INCOME ==========")

    for record in records:
        if record["metric"] in ("Revenue", "Net Income"):
            print({
                "company": record["company"],
                "metric": record["metric"],
                "value": str(record["value"]),
                "currency": record["currency"],
                "period_type": record["period_type"],
                "start_date": record["start_date"],
                "end_date": record["end_date"],
                "source_document_id": record["source_document_id"],
            })

    print("\n========== INGESTION COMPLETED ==========")


if __name__ == "__main__":
    main()
