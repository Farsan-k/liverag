
from app.crud import get_financial_metrics


def main():
    records = get_financial_metrics()

    print("Total database records:", len(records))

    print("\n--- REVENUE RECORDS ---")

    revenue_records = [
        record for record in records
        if "revenue" in str(record.get("metric", "")).lower()
    ]

    for record in revenue_records[:15]:
        print({
            "id": record.get("id"),
            "company": record.get("company"),
            "metric": record.get("metric"),
            "value": record.get("value"),
            "currency": record.get("currency"),
            "period_start": record.get("start_date"),
            "period_end": record.get("end_date"),
            "source_document_id": record.get("source_document_id"),
        })

    print("\n--- DISTINCT COMPANIES ---")
    print(sorted({
        str(record.get("company"))
        for record in revenue_records
    }))

    print("\n--- FILTER TEST ---")

    print(
        "Apple filter:",
        len(get_financial_metrics(company="Apple", metric="Revenue"))
    )

    print(
        "Revenue filter:",
        len(get_financial_metrics(metric="Revenue"))
    )


if __name__ == "__main__":
    main()
