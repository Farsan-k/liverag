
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
                record
                for record in records
                if not record.get("dimensions")
            ]

            print(f"\n{metric_name}")
            print("-" * 60)

            for record in sorted(
                consolidated,
                key=lambda item: item["end_date"],
                reverse=True,
            ):
                print(
                    f"Period: {record['start_date']} to "
                    f"{record['end_date']}"
                )
                print(
                    f"Value: {record['value']} "
                    f"{record['currency']}"
                )
                print()

            print(
                f"Consolidated records: {len(consolidated)}"
            )

    finally:
        db.close()


if __name__ == "__main__":
    main()
