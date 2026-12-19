
from app.analysis.service import extract_financial_document
from app.crud import get_financial_metrics


def main():
    document_id = 4

    print("Starting one controlled re-extraction...")

    result = extract_financial_document(
        financial_document_id=document_id
    )

    print(f"Extracted metrics: {len(result.metrics)}")

    records = get_financial_metrics(
        source_document_id=document_id
    )

    print(f"Persisted metrics: {len(records)}")

    for metric_name in ["Revenue", "Net Income"]:
        matching = [
            record for record in records
            if record["metric"] == metric_name
            and not record.get("dimensions")
        ]

        print(f"\n{metric_name}: {len(matching)} records")

        for record in matching:
            print({
                "id": record["id"],
                "value": str(record["value"]),
                "start_date": str(record["start_date"]),
                "end_date": str(record["end_date"]),
                "fact_id": record["provenance"].get("fact_id"),
            })


if __name__ == "__main__":
    main()
