
from app.analysis.fact_selection import FactSelectionRequest
from app.analysis.query_service import resolve_metric_from_database
from app.analysis.calculation_engine import calculate_net_profit_margin


def main():
    print("\n========== FINOVA AI FINANCIAL ANALYSIS ==========")

    common = {
        "company": "Apple Inc.",
        "period_start": "2025-09-28",
        "period_end": "2026-09-26",
        "currency": "USD",
        "consolidated_only": True,
    }

    print("\n[1] Resolving consolidated Revenue...")

    revenue_request = FactSelectionRequest(
        metric="Revenue",
        **common,
    )

    revenue_result = resolve_metric_from_database(revenue_request)

    print("Status:", revenue_result.status)
    print("Reason:", revenue_result.reason)

    if revenue_result.selected:
        print("Revenue:", revenue_result.selected.value)

    print("\n[2] Resolving consolidated Net Income...")

    income_request = FactSelectionRequest(
        metric="Net Income",
        **common,
    )

    income_result = resolve_metric_from_database(income_request)

    print("Status:", income_result.status)
    print("Reason:", income_result.reason)

    if income_result.selected:
        print("Net Income:", income_result.selected.value)

    print("\n[3] Calculating Net Profit Margin...")

    result = calculate_net_profit_margin(
        net_income=income_result,
        revenue=revenue_result,
    )

    print("Calculation status:", result.status)
    print("Formula:", result.formula)
    print("Value:", result.value)
    print("Errors:", result.errors)

    if result.is_calculated:
        print("\nSUCCESS: Financial analysis completed!")
    else:
        print("\nBLOCKED: Calculation requires further investigation.")

    print("\n========== END ==========")


if __name__ == "__main__":
    main()
