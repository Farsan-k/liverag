
from app.database import SessionLocal
from app.crud import get_financial_metrics


def main():
    db = SessionLocal()

    try:
        for metric_name in ["Revenue", "Net Income"]:
            records = get_financial_metrics(
                company="Apple Inc.",
                metric=metric_name,
            )

            consolidated = [
                record for record in records
                if not record.get("dimensions")
            ]

            print(f"\n{'=' * 70}")
            print(f"METRIC: {metric_name}")
            print(f"{'=' * 70}")

            for record in consolidated:
                print({
                    "id": record.get("id"),
                    "source_document_id": record.get("source_document_id"),
                    "value": str(record.get("value")),
                    "start_date": str(record.get("start_date")),
                    "end_date": str(record.get("end_date")),
                    "provenance": record.get("provenance"),
                    "evidence": record.get("evidence"),
                })

    finally:
        db.close()


if __name__ == "__main__":
    main()
