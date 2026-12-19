
from ..models import ValidationCheck, ValidationReport


def _get_unique(records, metric, year):
    matches = [r for r in records if r.metric == metric]

    if not matches:
        return None, f"Metric not found: {metric}"

    if len(matches) > 1:
        return None, f"Duplicate metric: {metric}"

    value = matches[0].value_for(year)

    if value is None:
        return None, f"Value missing for {metric}, year {year}"

    return value, None


def _sum_check(records, components, total_metric, year, tolerance=0):
    values = []

    for metric in components:
        value, error = _get_unique(records, metric, year)

        if error:
            return ValidationCheck(
                total_metric, year, "MISSING", reason=error
            )

        values.append(value)

    reported, error = _get_unique(records, total_metric, year)

    if error:
        return ValidationCheck(
            total_metric, year, "MISSING", reason=error
        )

    calculated = sum(values)
    difference = calculated - reported
    status = "PASS" if abs(difference) <= tolerance else "FAIL"

    return ValidationCheck(
        total_metric,
        year,
        status,
        calculated,
        reported,
        difference,
    )


def _derived_subtotal_check(
    records,
    components,
    parent_total_metric,
    subtract_metric,
    check_name,
    year,
    tolerance=0,
):
    """
    Calculate a subtotal when the filing does not report it directly.

    Example:
        Non-current assets = Total assets - Total current assets
    """

    values = []

    for metric in components:
        value, error = _get_unique(records, metric, year)

        if error:
            return ValidationCheck(
                check_name, year, "MISSING", reason=error
            )

        values.append(value)

    parent_total, error = _get_unique(
        records, parent_total_metric, year
    )

    if error:
        return ValidationCheck(
            check_name, year, "MISSING", reason=error
        )

    subtract_value, error = _get_unique(
        records, subtract_metric, year
    )

    if error:
        return ValidationCheck(
            check_name, year, "MISSING", reason=error
        )

    calculated = sum(values)
    reported = parent_total - subtract_value
    difference = calculated - reported
    status = "PASS" if abs(difference) <= tolerance else "FAIL"

    return ValidationCheck(
        check_name,
        year,
        status,
        calculated,
        reported,
        difference,
    )


def _accounting_equation(records, year, tolerance=0):
    assets, error = _get_unique(records, "Total assets", year)

    if error:
        return ValidationCheck(
            "Assets = Liabilities + Equity",
            year,
            "MISSING",
            reason=error,
        )

    liabilities, error = _get_unique(
        records, "Total liabilities", year
    )

    if error:
        return ValidationCheck(
            "Assets = Liabilities + Equity",
            year,
            "MISSING",
            reason=error,
        )

    equity, error = _get_unique(
        records, "Total shareholders' equity", year
    )

    if error:
        return ValidationCheck(
            "Assets = Liabilities + Equity",
            year,
            "MISSING",
            reason=error,
        )

    calculated = liabilities + equity
    difference = calculated - assets
    status = "PASS" if abs(difference) <= tolerance else "FAIL"

    return ValidationCheck(
        "Assets = Liabilities + Equity",
        year,
        status,
        calculated,
        assets,
        difference,
    )


APPLE_DEFINITIONS = [
    (
        "Total current assets",
        [
            "Cash and cash equivalents",
            "Marketable securities (current)",
            "Accounts receivable, net",
            "Vendor non-trade receivables",
            "Inventories",
            "Other current assets",
        ],
    ),
    (
        "Total non-current assets",
        [
            "Marketable securities (non-current)",
            "Property, plant and equipment, net",
            "Other non-current assets",
        ],
    ),
    ("Total assets", ["Total current assets", "Total non-current assets"]),
    (
        "Total current liabilities",
        [
            "Accounts payable",
            "Other current liabilities",
            "Deferred revenue",
            "Commercial paper",
            "Term debt (current)",
        ],
    ),
    (
        "Total non-current liabilities",
        ["Term debt (non-current)", "Other non-current liabilities"],
    ),
    (
        "Total liabilities",
        ["Total current liabilities", "Total non-current liabilities"],
    ),
    (
        "Total shareholders' equity",
        [
            "Common stock and additional paid-in capital",
            "Accumulated deficit",
            "Accumulated other comprehensive loss",
        ],
    ),
]


MICROSOFT_CURRENT_ASSETS = [
    "Cash and cash equivalents",
    "Short-term investments",
    "Accounts receivable, net of allowance for doubtful accounts of $944 and $830",
    "Inventories",
    "Other current assets",
]

MICROSOFT_NON_CURRENT_ASSETS = [
    "Property and equipment, net of accumulated depreciation of $93,653 and $76,421",
    "Operating lease right-of-use assets",
    "Equity and other investments",
    "Goodwill",
    "Intangible assets, net",
    "Other long-term assets",
]

MICROSOFT_CURRENT_LIABILITIES = [
    "Accounts payable",
    "Short-term debt",
    "Current portion of long-term debt",
    "Accrued compensation",
    "Short-term income taxes",
    "Short-term unearned revenue",
    "Other current liabilities",
]

MICROSOFT_NON_CURRENT_LIABILITIES = [
    "Long-term debt",
    "Long-term income taxes",
    "Long-term unearned revenue",
    "Deferred income taxes",
    "Operating lease liabilities",
    "Other long-term liabilities",
]

MICROSOFT_EQUITY = [
    "Common stock and paid-in capital",
    "Retained earnings",
    "Accumulated other comprehensive loss",
]


def _validate_apple(records, years, tolerance):
    checks = []

    for year in map(str, years):
        for total_metric, components in APPLE_DEFINITIONS:
            checks.append(
                _sum_check(
                    records, components, total_metric, year, tolerance
                )
            )

        checks.append(
            _accounting_equation(records, year, tolerance)
        )

    return ValidationReport(checks)


def _validate_microsoft(records, years, tolerance):
    checks = []

    for year in map(str, years):

        # 1. Current assets
        checks.append(
            _sum_check(
                records,
                MICROSOFT_CURRENT_ASSETS,
                "Total current assets",
                year,
                tolerance,
            )
        )

        # 2. Non-current assets (derived subtotal)
        checks.append(
            _derived_subtotal_check(
                records,
                MICROSOFT_NON_CURRENT_ASSETS,
                "Total assets",
                "Total current assets",
                "Total non-current assets",
                year,
                tolerance,
            )
        )

        # 3. Total assets
        checks.append(
            _sum_check(
                records,
                ["Total current assets"] + MICROSOFT_NON_CURRENT_ASSETS,
                "Total assets",
                year,
                tolerance,
            )
        )

        # 4. Current liabilities
        checks.append(
            _sum_check(
                records,
                MICROSOFT_CURRENT_LIABILITIES,
                "Total current liabilities",
                year,
                tolerance,
            )
        )

        # 5. Non-current liabilities (derived subtotal)
        checks.append(
            _derived_subtotal_check(
                records,
                MICROSOFT_NON_CURRENT_LIABILITIES,
                "Total liabilities",
                "Total current liabilities",
                "Total non-current liabilities",
                year,
                tolerance,
            )
        )

        # 6. Total liabilities
        checks.append(
            _sum_check(
                records,
                ["Total current liabilities"]
                + MICROSOFT_NON_CURRENT_LIABILITIES,
                "Total liabilities",
                year,
                tolerance,
            )
        )

        # 7. Shareholders' equity
        checks.append(
            _sum_check(
                records,
                MICROSOFT_EQUITY,
                "Total shareholders' equity",
                year,
                tolerance,
            )
        )

        # 8. Accounting equation
        checks.append(
            _accounting_equation(records, year, tolerance)
        )

    return ValidationReport(checks)


def validate_balance_sheet(
    records,
    years,
    tolerance=0,
    profile="apple",
):
    """
    Validate a balance sheet using a company-specific component profile.

    Supported profiles:
        apple
        microsoft

    Missing components are never silently treated as zero.
    """

    profile_key = str(profile).strip().lower()

    if profile_key in {"apple", "apple inc.", "aapl"}:
        return _validate_apple(records, years, tolerance)

    if profile_key in {
        "microsoft",
        "microsoft corporation",
        "msft",
    }:
        return _validate_microsoft(records, years, tolerance)

    raise ValueError(
        f"Unsupported balance-sheet validation profile: {profile}"
    )
