
from collections import defaultdict
from dataclasses import dataclass
from decimal import Decimal

from app.analysis.metrics import normalize_metric_label
from app.analysis.schemas import FinancialMetric


@dataclass(frozen=True)
class StatementValidationCheck:
    name: str
    fiscal_year: int
    status: str
    calculated: Decimal
    reported: Decimal
    difference: Decimal


@dataclass(frozen=True)
class StatementValidationReport:
    checks: tuple[StatementValidationCheck, ...]
    skipped_checks: tuple[str, ...]

    @property
    def passed(self) -> int:
        return sum(check.status == "PASS" for check in self.checks)

    @property
    def failed(self) -> int:
        return sum(check.status == "FAIL" for check in self.checks)


METRIC_ALIASES = {
    "cost of revenue": "Cost of Revenue",
    "operating expenses": "Operating Expenses",
    "total shareholders' equity": "Total Equity",
    "total stockholders' equity": "Total Equity",
}


def _canonical_name(name: str) -> str:
    normalized = normalize_metric_label(name)

    if normalized:
        return normalized

    key = " ".join(name.strip().casefold().split())
    return METRIC_ALIASES.get(key, " ".join(name.strip().split()))


def _period_key(metric: FinancialMetric) -> tuple:
    period = metric.period

    return (
        period.fiscal_year,
        period.fiscal_period,
        period.period_scope,
        period.period_type,
        period.start_date,
        period.end_date,
        period.instant_date,
    )


def _get_unique_metric(metrics, name):
    matches = [
        metric
        for metric in metrics
        if _canonical_name(metric.metric).casefold() == name.casefold()
        and not metric.dimensions
    ]

    if len(matches) == 0:
        return None, "missing"

    if len(matches) > 1:
        return None, "duplicate"

    return matches[0], None


def _unit_scale(unit: str) -> Decimal | None:
    """Return the scale multiplier for a recognized financial unit."""

    normalized = " ".join(
        unit.strip().casefold().replace("_", " ").split()
    )

    scales = {
        "unit": Decimal("1"),
        "units": Decimal("1"),
        "thousand": Decimal("1000"),
        "thousands": Decimal("1000"),
        "usd thousand": Decimal("1000"),
        "usd thousands": Decimal("1000"),
        "million": Decimal("1000000"),
        "millions": Decimal("1000000"),
        "usd million": Decimal("1000000"),
        "usd millions": Decimal("1000000"),
        "billion": Decimal("1000000000"),
        "billions": Decimal("1000000000"),
        "usd billion": Decimal("1000000000"),
        "usd billions": Decimal("1000000000"),
    }

    return scales.get(normalized)


def _check_formula(
    metrics,
    components,
    total_name,
    fiscal_year,
    check_name,
    tolerance=Decimal("0"),
):
    component_metrics = []

    for name in components:
        metric, reason = _get_unique_metric(metrics, name)

        if reason:
            return None, f"{reason} component: {name}"

        component_metrics.append(metric)

    total_metric, reason = _get_unique_metric(metrics, total_name)

    if reason:
        return None, f"{reason} result: {total_name}"

    selected = component_metrics + [total_metric]

    # All metrics must belong to the same company.
    companies = {metric.company for metric in selected}

    if len(companies) != 1:
        return None, "company mismatch"

    # All metrics must use the same currency.
    currencies = {metric.currency for metric in selected}

    if len(currencies) != 1:
        return None, "currency mismatch"

    # Normalize supported units into scale multipliers.
    scales = [
        _unit_scale(metric.unit)
        for metric in selected
    ]

    if any(scale is None for scale in scales):
        return None, "unsupported or unknown unit"

    # Convert component values into the result metric's scale.
    target_scale = scales[-1]

    normalized_values = [
        metric.value * source_scale / target_scale
        for metric, source_scale in zip(
            component_metrics,
            scales[:-1],
        )
    ]

    # The caller groups by complete reporting-period identity.
    period_keys = {_period_key(metric) for metric in selected}

    if len(period_keys) != 1:
        return None, "reporting period mismatch"

    if check_name.startswith("Assets"):
        calculated = sum(
            normalized_values,
            Decimal("0"),
        )
    else:
        calculated = (
            normalized_values[0] - normalized_values[1]
        )

    reported = total_metric.value
    difference = calculated - reported

    return (
        StatementValidationCheck(
            name=check_name,
            fiscal_year=fiscal_year,
            status=(
                "PASS"
                if abs(difference) <= tolerance
                else "FAIL"
            ),
            calculated=calculated,
            reported=reported,
            difference=difference,
        ),
        None,
    )


def validate_financial_statement(
    metrics: list[FinancialMetric],
    tolerance: Decimal = Decimal("0"),
) -> StatementValidationReport:

    if tolerance < 0:
        raise ValueError("Tolerance cannot be negative.")

    grouped = defaultdict(list)

    for metric in metrics:
        if metric.period.fiscal_year is None:
            continue

        grouped[_period_key(metric)].append(metric)

    checks = []
    skipped = []

    definitions = [
        (
            ["Revenue", "Cost of Revenue"],
            "Gross Profit",
            "Gross profit = Revenue - Cost of Revenue",
        ),
        (
            ["Gross Profit", "Operating Expenses"],
            "Operating Income",
            "Operating income = Gross Profit - Operating Expenses",
        ),
        (
            ["Total Liabilities", "Total Equity"],
            "Total Assets",
            "Assets = Liabilities + Equity",
        ),
    ]

    for period_key, period_metrics in sorted(
        grouped.items(),
        key=lambda item: (
            item[0][0],
            str(item[0][1]),
            str(item[0][2]),
            str(item[0][3]),
        ),
    ):
        fiscal_year = period_key[0]

        period_label = (
            f"FY{fiscal_year} {period_key[1]}"
        )

        for components, total_name, check_name in definitions:
            check, reason = _check_formula(
                metrics=period_metrics,
                components=components,
                total_name=total_name,
                fiscal_year=fiscal_year,
                check_name=check_name,
                tolerance=tolerance,
            )

            if check is None:
                skipped.append(
                    f"{period_label}: {check_name} ({reason})"
                )
            else:
                checks.append(check)

    return StatementValidationReport(
        checks=tuple(checks),
        skipped_checks=tuple(skipped),
    )
