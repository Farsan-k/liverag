
from app.analysis.fact_selection import FactSelectionRequest
from app.analysis.query_service import resolve_metric_from_database
from app.analysis.calculation_engine import calculate_revenue_growth


def resolve_revenue(start_date, end_date):
    request = FactSelectionRequest(
        metric="Revenue",
        company="Apple Inc.",
        period_start=start_date,
        period_end=end_date,
        currency="USD",
        consolidated_only=True,
    )

    return resolve_metric_from_database(request)


def main():
    print("\n========== APPLE REVENUE GROWTH ANALYSIS ==========")

    print("\n[1] Resolving FY2026 revenue...")
    current = resolve_revenue(
        "2025-09-28",
        "2026-09-26",
    )

    print("Status:", current.status)
    print("Reason:", current.reason)

    if current.selected:
        print("FY2026 Revenue:", current.selected.value)

    print("\n[2] Resolving FY2025 revenue...")
    previous = resolve_revenue(
        "2024-09-29",
        "2025-09-27",
    )

    print("Status:", previous.status)
    print("Reason:", previous.reason)

    if previous.selected:
        print("FY2025 Revenue:", previous.selected.value)

    print("\n[3] Calculating revenue growth...")

    result = calculate_revenue_growth(
        current_revenue=current,
        previous_revenue=previous,
    )

    print("Calculation status:", result.status)
    print("Formula:", result.formula)
    print("Growth:", result.value, result.unit)
    print("Errors:", result.errors)

    if result.is_calculated:
        print("\nSUCCESS: Revenue growth calculated!")
    else:
        print("\nBLOCKED: Revenue growth calculation failed.")

    print("\n========== END ==========")


if __name__ == "__main__":
    main()
