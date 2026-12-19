
from app.analysis.query_service import (
    get_available_reporting_periods,
    resolve_fiscal_year_period,
)


def main():
    company = "Apple Inc."

    print("\nAVAILABLE REVENUE PERIODS")

    periods = get_available_reporting_periods(
        company,
        "Revenue",
    )

    for period in periods:
        print(period)

    print("\nFY2026 RESOLUTION")

    result = resolve_fiscal_year_period(
        company,
        "Revenue",
        "FY2026",
    )

    print(result)

    print("\nFY2025 RESOLUTION")

    result = resolve_fiscal_year_period(
        company,
        "Revenue",
        "FY2025",
    )

    print(result)


if __name__ == "__main__":
    main()
