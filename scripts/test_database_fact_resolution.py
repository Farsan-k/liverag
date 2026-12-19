
from app.analysis.fact_selection import FactSelectionRequest
from app.analysis.query_service import resolve_metric_from_database


def main():
    request = FactSelectionRequest(
        metric="Revenue",
        company="Apple Inc.",
        period_start="2025-09-28",
        period_end="2026-09-26",
        currency="USD",
        consolidated_only=True,
    )

    result = resolve_metric_from_database(request)

    print("\n--- DATABASE FACT RESOLUTION ---")
    print("Status:", result.status)
    print("Selected value:", result.selected.value if result.selected else None)
    print("Selected fact ID:", result.selected.source.fact_id if result.selected else None)
    print("Duplicate sources:", len(result.duplicate_sources))
    print("Unique candidates:", len(result.candidates))
    print("Rejected count:", result.rejected_count)
    print("Reason:", result.reason)


if __name__ == "__main__":
    main()
