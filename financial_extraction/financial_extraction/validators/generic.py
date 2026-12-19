
from decimal import Decimal

from ..models import ValidationCheck, ValidationReport


def _get_unique_record(records, metric, year):
    matches = [
        record for record in records
        if record.metric == metric
    ]

    if len(matches) != 1:
        return None

    record = matches[0]
    value = record.value_for(year)

    if value is None:
        return None

    return record, value


def _compatible_units(records):
    currencies = {record.currency for record in records}
    units = {record.unit for record in records}

    return len(currencies) == 1 and len(units) == 1


def _formula_check(
    records,
    components,
    total_metric,
    year,
    check_name,
    tolerance=Decimal("0"),
):
    component_results = [
        _get_unique_record(records, metric, year)
        for metric in components
    ]

    total_result = _get_unique_record(
        records,
        total_metric,
        year,
    )

    # Skip checks when required metrics are missing or ambiguous.
    if any(result is None for result in component_results):
        return None

    if total_result is None:
        return None

    selected_records = [
        result[0] for result in component_results
    ] + [total_result[0]]

    # Avoid comparing incompatible currencies or units.
    if not _compatible_units(selected_records):
        return None

    # Income statement formulas use subtraction.
    # The accounting equation uses addition.
    if check_name.startswith("Assets"):
        calculated = sum(
            (result[1] for result in component_results),
            Decimal("0"),
        )
    else:
        calculated = (
            component_results[0][1]
            - component_results[1][1]
        )

    reported = total_result[1]
    difference = calculated - reported

    status = (
        "PASS"
        if abs(difference) <= tolerance
        else "FAIL"
    )

    return ValidationCheck(
        name=check_name,
        year=str(year),
        status=status,
        calculated=calculated,
        reported=reported,
        difference=difference,
    )


def validate_generic_financials(
    records,
    years,
    tolerance=Decimal("0"),
):
    """
    Validate available generic financial relationships.

    Missing or ambiguous metrics are skipped rather than
    treated as zero or reported as successful calculations.
    """

    checks = []

    definitions = [
        (
            ["Revenue", "Cost of revenue"],
            "Gross profit",
            "Gross profit = Revenue - Cost of revenue",
        ),
        (
            ["Gross profit", "Operating expenses"],
            "Operating income",
            "Operating income = Gross profit - Operating expenses",
        ),
        (
            ["Total liabilities", "Total shareholders' equity"],
            "Total assets",
            "Assets = Liabilities + Equity",
        ),
    ]

    for year in map(str, years):
        for components, total_metric, check_name in definitions:
            check = _formula_check(
                records=records,
                components=components,
                total_metric=total_metric,
                year=year,
                check_name=check_name,
                tolerance=tolerance,
            )

            if check is not None:
                checks.append(check)

    return ValidationReport(checks)
