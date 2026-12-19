
from app.crud import get_financial_metrics

records = get_financial_metrics(
    company="Apple Inc.",
)

seen = set()

print("\n========== AVAILABLE APPLE REPORTING PERIODS ==========")

for record in records:
    if record["metric"] not in ("Revenue", "Net Income"):
        continue

    period = (
        record["metric"],
        record.get("period_label"),
        record.get("period_type"),
        record.get("start_date"),
        record.get("end_date"),
        record.get("instant_date"),
        tuple(sorted((record.get("dimensions") or {}).items())),
    )

    if period in seen:
        continue

    seen.add(period)

    print({
        "metric": record["metric"],
        "period_label": record.get("period_label"),
        "period_type": record.get("period_type"),
        "start_date": record.get("start_date"),
        "end_date": record.get("end_date"),
        "instant_date": record.get("instant_date"),
        "dimensions": record.get("dimensions"),
    })

print("\nUnique metric-period combinations:", len(seen))
