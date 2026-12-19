
from app.crud import get_financial_metrics

records = get_financial_metrics(
    company="Apple Inc."
)

print("\n========== FY2026 REVENUE AND NET INCOME ==========")

for record in records:
    if record["metric"] not in ("Revenue", "Net Income"):
        continue

    if str(record["end_date"]) != "2026-09-26":
        continue

    provenance = record.get("provenance") or {}
    evidence = record.get("evidence") or {}

    print({
        "metric": record["metric"],
        "value": str(record["value"]),
        "dimensions": record.get("dimensions"),
        "context_ref": provenance.get("context_ref"),
        "fact_id": provenance.get("fact_id"),
        "original_label": evidence.get("original_label"),
        "source_reference": provenance.get("source_reference"),
    })
