
from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta
from decimal import Decimal
from typing import Literal

from app.analysis.calculations import (
    free_cash_flow,
    percentage_change,
    profit_margin,
    revenue_growth,
    working_capital,
)
from app.analysis.ratios import (
    current_ratio,
    debt_to_equity_ratio,
    gross_profit_margin,
    operating_profit_margin,
    quick_ratio,
    return_on_assets,
    return_on_equity,
)
from app.analysis.resolution import ResolutionResult
from app.analysis.schemas import FinancialMetric


CalculationStatus = Literal["calculated", "blocked"]


@dataclass(frozen=True)
class CalculationResult:
    metric: str
    status: CalculationStatus
    value: Decimal | None
    unit: str
    formula: str
    inputs: tuple[FinancialMetric, ...]
    errors: tuple[str, ...]

    @property
    def is_calculated(self) -> bool:
        return self.status == "calculated"


def _get_resolved_metric(
    result: ResolutionResult,
    input_name: str,
) -> tuple[FinancialMetric | None, str | None]:
    if not isinstance(result, ResolutionResult):
        raise TypeError(
            f"{input_name} must be a ResolutionResult"
        )

    if not result.is_resolved or result.selected is None:
        return None, (
            f"{input_name} is not resolved: {result.status}. "
            f"{result.reason}"
        )

    return result.selected, None


def _validate_same_company(
    metrics: tuple[FinancialMetric, ...],
) -> str | None:
    companies = {
        (metric.company or "").strip().casefold()
        for metric in metrics
    }

    if "" in companies or len(companies) != 1:
        return "Calculation inputs belong to different companies."

    return None


def _validate_same_currency(
    metrics: tuple[FinancialMetric, ...],
) -> str | None:
    currencies = {
        metric.currency
        for metric in metrics
    }

    if len(currencies) != 1:
        return "Calculation inputs use different currencies."

    return None


def _normalize_unit_key(unit: str) -> str:
    normalized = (unit or "").strip().casefold()
    if normalized.startswith("iso4217:"):
        return normalized.split(":", 1)[1]
    return normalized


def _validate_same_unit(
    metrics: tuple[FinancialMetric, ...],
) -> str | None:
    units = {_normalize_unit_key(metric.unit) for metric in metrics}
    if len(units) != 1:
        return "Calculation inputs use incompatible units."
    return None


def _same_reporting_period(
    first: FinancialMetric,
    second: FinancialMetric,
) -> bool:
    return (
        first.period.period_type == second.period.period_type
        and first.period.start_date == second.period.start_date
        and first.period.end_date == second.period.end_date
        and first.period.instant_date == second.period.instant_date
    )


def _compatible_income_to_balance_period(
    flow_metric: FinancialMetric,
    balance_metric: FinancialMetric,
) -> bool:
    """Duration income/flow metric ends on instant balance-sheet date."""
    if flow_metric.period.period_type != "duration":
        return False
    if balance_metric.period.period_type != "instant":
        return False
    return (
        flow_metric.period.end_date is not None
        and balance_metric.period.instant_date is not None
        and flow_metric.period.end_date == balance_metric.period.instant_date
    )


def _run_aligned_calculation(
    *,
    metric_name: str,
    unit: str,
    formula: str,
    named_results: list[tuple[str, ResolutionResult]],
    compute_fn,
    period_mode: Literal["same", "flow_to_instant"] = "same",
) -> CalculationResult:
    """Resolve, validate alignment, and compute a deterministic metric."""
    resolved: list[FinancialMetric] = []
    errors: list[str] = []

    for label, res in named_results:
        item, err = _get_resolved_metric(res, label)
        if err is not None:
            errors.append(err)
        elif item is not None:
            resolved.append(item)

    inputs = tuple(resolved)
    if errors:
        return CalculationResult(
            metric=metric_name,
            status="blocked",
            value=None,
            unit=unit,
            formula=formula,
            inputs=inputs,
            errors=tuple(errors),
        )

    company_err = _validate_same_company(inputs)
    currency_err = _validate_same_currency(inputs)
    unit_err = _validate_same_unit(inputs)
    compat_errors = [e for e in (company_err, currency_err, unit_err) if e]
    if compat_errors:
        return CalculationResult(
            metric=metric_name,
            status="blocked",
            value=None,
            unit=unit,
            formula=formula,
            inputs=inputs,
            errors=tuple(compat_errors),
        )

    if period_mode == "same":
        first = inputs[0]
        if any(not _same_reporting_period(first, other) for other in inputs[1:]):
            return CalculationResult(
                metric=metric_name,
                status="blocked",
                value=None,
                unit=unit,
                formula=formula,
                inputs=inputs,
                errors=(
                    f"{metric_name} inputs must use the same reporting period.",
                ),
            )
    elif period_mode == "flow_to_instant":
        flow_metric, balance_metric = inputs[0], inputs[1]
        if not _compatible_income_to_balance_period(flow_metric, balance_metric):
            return CalculationResult(
                metric=metric_name,
                status="blocked",
                value=None,
                unit=unit,
                formula=formula,
                inputs=inputs,
                errors=(
                    f"{metric_name} requires matching duration end date and balance-sheet instant date.",
                ),
            )

    try:
        value = compute_fn(*[item.value for item in inputs])
    except (ValueError, TypeError, ZeroDivisionError) as exc:
        return CalculationResult(
            metric=metric_name,
            status="blocked",
            value=None,
            unit=unit,
            formula=formula,
            inputs=inputs,
            errors=(str(exc),),
        )

    return CalculationResult(
        metric=metric_name,
        status="calculated",
        value=value,
        unit=unit,
        formula=formula,
        inputs=inputs,
        errors=(),
    )



def calculate_revenue_growth(
    current_revenue: ResolutionResult,
    previous_revenue: ResolutionResult,
) -> CalculationResult:
    formula = (
        "((Current Revenue - Previous Revenue) "
        "/ Previous Revenue) × 100"
    )

    current, current_error = _get_resolved_metric(
        current_revenue,
        "Current revenue",
    )

    previous, previous_error = _get_resolved_metric(
        previous_revenue,
        "Previous revenue",
    )

    errors = tuple(
        error
        for error in (current_error, previous_error)
        if error is not None
    )

    inputs = tuple(
        metric
        for metric in (current, previous)
        if metric is not None
    )

    if errors:
        return CalculationResult(
            metric="Revenue Growth",
            status="blocked",
            value=None,
            unit="%",
            formula=formula,
            inputs=inputs,
            errors=errors,
        )

    assert current is not None and previous is not None

    # Validate company and currency.
    company_error = _validate_same_company(inputs)
    currency_error = _validate_same_currency(inputs)

    if company_error or currency_error:
        return CalculationResult(
            metric="Revenue Growth",
            status="blocked",
            value=None,
            unit="%",
            formula=formula,
            inputs=inputs,
            errors=tuple(
                error
                for error in (company_error, currency_error)
                if error is not None
            ),
        )

    # Revenue growth requires duration reporting periods.
    if (
        current.period.period_type != "duration"
        or previous.period.period_type != "duration"
    ):
        return CalculationResult(
            metric="Revenue Growth",
            status="blocked",
            value=None,
            unit="%",
            formula=formula,
            inputs=inputs,
            errors=(
                "Revenue growth requires duration reporting periods.",
            ),
        )

    # Validate reporting period dates.
    if (
        current.period.start_date is None
        or current.period.end_date is None
        or previous.period.start_date is None
        or previous.period.end_date is None
    ):
        return CalculationResult(
            metric="Revenue Growth",
            status="blocked",
            value=None,
            unit="%",
            formula=formula,
            inputs=inputs,
            errors=(
                "Revenue growth requires complete reporting period dates.",
            ),
        )

    # Validate date ranges.
    if (
        current.period.start_date > current.period.end_date
        or previous.period.start_date > previous.period.end_date
    ):
        return CalculationResult(
            metric="Revenue Growth",
            status="blocked",
            value=None,
            unit="%",
            formula=formula,
            inputs=inputs,
            errors=(
                "Reporting period start date cannot be later than end date.",
            ),
        )

    # Current period must follow previous period.
    if current.period.end_date <= previous.period.end_date:
        return CalculationResult(
            metric="Revenue Growth",
            status="blocked",
            value=None,
            unit="%",
            formula=formula,
            inputs=inputs,
            errors=(
                "Current revenue must belong to a later reporting period.",
            ),
        )

    # Both periods must have comparable durations.
    current_duration = (
        current.period.end_date - current.period.start_date
    )

    previous_duration = (
        previous.period.end_date - previous.period.start_date
    )

    if abs(current_duration - previous_duration) > timedelta(days=1):
        return CalculationResult(
            metric="Revenue Growth",
            status="blocked",
            value=None,
            unit="%",
            formula=formula,
            inputs=inputs,
            errors=(
                "Revenue growth requires comparable reporting period durations.",
            ),
        )

    # Check whether these are consecutive annual periods.
    consecutive_annual = (
        current.period.start_date
        == previous.period.end_date + timedelta(days=1)
    )

    # Check whether these are matching quarters
    # in consecutive fiscal years.
    current_fiscal_year = getattr(
        current.period,
        "fiscal_year",
        None,
    )

    previous_fiscal_year = getattr(
        previous.period,
        "fiscal_year",
        None,
    )

    current_fiscal_period = getattr(
        current.period,
        "fiscal_period",
        None,
    )

    previous_fiscal_period = getattr(
        previous.period,
        "fiscal_period",
        None,
    )

    current_scope = getattr(
        current.period,
        "period_scope",
        None,
    )

    previous_scope = getattr(
        previous.period,
        "period_scope",
        None,
    )

    consecutive_quarterly = (
        current_fiscal_year is not None
        and previous_fiscal_year is not None
        and current_fiscal_year == previous_fiscal_year + 1
        and current_fiscal_period in {"Q1", "Q2", "Q3", "Q4"}
        and current_fiscal_period == previous_fiscal_period
        and current_scope in {"standalone", "ytd"}
        and current_scope == previous_scope
    )

    if not (consecutive_annual or consecutive_quarterly):
        return CalculationResult(
            metric="Revenue Growth",
            status="blocked",
            value=None,
            unit="%",
            formula=formula,
            inputs=inputs,
            errors=(
                "Revenue growth requires consecutive annual periods "
                "or matching quarters in consecutive fiscal years "
                "with the same reporting scope.",
            ),
        )

    # Perform deterministic calculation.
    try:
        value = revenue_growth(
            current.value,
            previous.value,
        )

    except (ValueError, TypeError, ZeroDivisionError) as exc:
        return CalculationResult(
            metric="Revenue Growth",
            status="blocked",
            value=None,
            unit="%",
            formula=formula,
            inputs=inputs,
            errors=(str(exc),),
        )

    return CalculationResult(
        metric="Revenue Growth",
        status="calculated",
        value=value,
        unit="%",
        formula=formula,
        inputs=inputs,
        errors=(),
    )



def calculate_net_profit_margin(
    net_income: ResolutionResult,
    revenue: ResolutionResult,
) -> CalculationResult:
    formula = "(Net Income / Revenue) × 100"

    profit, profit_error = _get_resolved_metric(
        net_income,
        "Net income",
    )

    sales, revenue_error = _get_resolved_metric(
        revenue,
        "Revenue",
    )

    errors = tuple(
        error
        for error in (profit_error, revenue_error)
        if error is not None
    )

    inputs = tuple(
        metric
        for metric in (profit, sales)
        if metric is not None
    )

    if errors:
        return CalculationResult(
            metric="Net Profit Margin",
            status="blocked",
            value=None,
            unit="%",
            formula=formula,
            inputs=inputs,
            errors=errors,
        )

    assert profit is not None and sales is not None

    company_error = _validate_same_company(inputs)
    currency_error = _validate_same_currency(inputs)

    if company_error or currency_error:
        return CalculationResult(
            metric="Net Profit Margin",
            status="blocked",
            value=None,
            unit="%",
            formula=formula,
            inputs=inputs,
            errors=tuple(
                error
                for error in (company_error, currency_error)
                if error is not None
            ),
        )

    if not _same_reporting_period(profit, sales):
        return CalculationResult(
            metric="Net Profit Margin",
            status="blocked",
            value=None,
            unit="%",
            formula=formula,
            inputs=inputs,
            errors=(
                "Net income and revenue must use the same reporting period.",
            ),
        )

    try:
        value = profit_margin(
            profit.value,
            sales.value,
        )

    except (ValueError, TypeError) as exc:
        return CalculationResult(
            metric="Net Profit Margin",
            status="blocked",
            value=None,
            unit="%",
            formula=formula,
            inputs=inputs,
            errors=(str(exc),),
        )

    return CalculationResult(
        metric="Net Profit Margin",
        status="calculated",
        value=value,
        unit="%",
        formula=formula,
        inputs=inputs,
        errors=(),
    )


def calculate_gross_profit_margin(
    gross_profit: ResolutionResult,
    revenue: ResolutionResult,
) -> CalculationResult:
    return _run_aligned_calculation(
        metric_name="Gross Profit Margin",
        unit="%",
        formula="(Gross Profit / Revenue) × 100",
        named_results=[("Gross profit", gross_profit), ("Revenue", revenue)],
        compute_fn=gross_profit_margin,
        period_mode="same",
    )


def calculate_operating_profit_margin(
    operating_income: ResolutionResult,
    revenue: ResolutionResult,
) -> CalculationResult:
    return _run_aligned_calculation(
        metric_name="Operating Profit Margin",
        unit="%",
        formula="(Operating Income / Revenue) × 100",
        named_results=[
            ("Operating income", operating_income),
            ("Revenue", revenue),
        ],
        compute_fn=operating_profit_margin,
        period_mode="same",
    )


def calculate_current_ratio(
    current_assets: ResolutionResult,
    current_liabilities: ResolutionResult,
) -> CalculationResult:
    return _run_aligned_calculation(
        metric_name="Current Ratio",
        unit="x",
        formula="Current Assets / Current Liabilities",
        named_results=[
            ("Current assets", current_assets),
            ("Current liabilities", current_liabilities),
        ],
        compute_fn=current_ratio,
        period_mode="same",
    )


def calculate_quick_ratio(
    current_assets: ResolutionResult,
    inventory: ResolutionResult,
    current_liabilities: ResolutionResult,
) -> CalculationResult:
    return _run_aligned_calculation(
        metric_name="Quick Ratio",
        unit="x",
        formula="(Current Assets - Inventory) / Current Liabilities",
        named_results=[
            ("Current assets", current_assets),
            ("Inventory", inventory),
            ("Current liabilities", current_liabilities),
        ],
        compute_fn=quick_ratio,
        period_mode="same",
    )


def calculate_debt_to_equity_ratio(
    total_debt: ResolutionResult,
    total_equity: ResolutionResult,
) -> CalculationResult:
    return _run_aligned_calculation(
        metric_name="Debt to Equity Ratio",
        unit="x",
        formula="Total Debt / Total Equity",
        named_results=[
            ("Total debt", total_debt),
            ("Total equity", total_equity),
        ],
        compute_fn=debt_to_equity_ratio,
        period_mode="same",
    )


def calculate_return_on_assets(
    net_income: ResolutionResult,
    total_assets: ResolutionResult,
) -> CalculationResult:
    return _run_aligned_calculation(
        metric_name="Return on Assets",
        unit="%",
        formula="(Net Income / Total Assets) × 100",
        named_results=[
            ("Net income", net_income),
            ("Total assets", total_assets),
        ],
        compute_fn=return_on_assets,
        period_mode="flow_to_instant",
    )


def calculate_return_on_equity(
    net_income: ResolutionResult,
    total_equity: ResolutionResult,
) -> CalculationResult:
    return _run_aligned_calculation(
        metric_name="Return on Equity",
        unit="%",
        formula="(Net Income / Total Equity) × 100",
        named_results=[
            ("Net income", net_income),
            ("Total equity", total_equity),
        ],
        compute_fn=return_on_equity,
        period_mode="flow_to_instant",
    )


def calculate_working_capital(
    current_assets: ResolutionResult,
    current_liabilities: ResolutionResult,
) -> CalculationResult:
    unit = (
        current_assets.selected.currency
        or current_assets.selected.unit
        if current_assets.is_resolved and current_assets.selected
        else "USD"
    )
    return _run_aligned_calculation(
        metric_name="Working Capital",
        unit=unit,
        formula="Current Assets - Current Liabilities",
        named_results=[
            ("Current assets", current_assets),
            ("Current liabilities", current_liabilities),
        ],
        compute_fn=working_capital,
        period_mode="same",
    )


def calculate_free_cash_flow(
    operating_cash_flow: ResolutionResult,
    capital_expenditure: ResolutionResult,
) -> CalculationResult:
    unit = (
        operating_cash_flow.selected.currency
        or operating_cash_flow.selected.unit
        if operating_cash_flow.is_resolved and operating_cash_flow.selected
        else "USD"
    )
    return _run_aligned_calculation(
        metric_name="Free Cash Flow",
        unit=unit,
        formula="Operating Cash Flow - Capital Expenditure",
        named_results=[
            ("Operating cash flow", operating_cash_flow),
            ("Capital expenditure", capital_expenditure),
        ],
        compute_fn=free_cash_flow,
        period_mode="same",
    )


def calculate_period_growth(
    metric_name: str,
    current_result: ResolutionResult,
    previous_result: ResolutionResult,
) -> CalculationResult:
    """Calculate percentage change across two compatible periods for any metric."""
    formula = f"(({metric_name} Current - {metric_name} Previous) / |{metric_name} Previous|) × 100"
    current, current_error = _get_resolved_metric(current_result, f"Current {metric_name}")
    previous, previous_error = _get_resolved_metric(previous_result, f"Previous {metric_name}")

    errors = tuple(e for e in (current_error, previous_error) if e is not None)
    inputs = tuple(m for m in (current, previous) if m is not None)
    if errors:
        return CalculationResult(
            metric=f"{metric_name} Growth",
            status="blocked",
            value=None,
            unit="%",
            formula=formula,
            inputs=inputs,
            errors=errors,
        )

    assert current is not None and previous is not None
    compat_errors = [
        e
        for e in (
            _validate_same_company(inputs),
            _validate_same_currency(inputs),
            _validate_same_unit(inputs),
        )
        if e
    ]
    if compat_errors:
        return CalculationResult(
            metric=f"{metric_name} Growth",
            status="blocked",
            value=None,
            unit="%",
            formula=formula,
            inputs=inputs,
            errors=tuple(compat_errors),
        )

    if current.period.period_type != previous.period.period_type:
        return CalculationResult(
            metric=f"{metric_name} Growth",
            status="blocked",
            value=None,
            unit="%",
            formula=formula,
            inputs=inputs,
            errors=("Comparison inputs must share the same period type.",),
        )

    cur_date = current.period.end_date or current.period.instant_date
    prev_date = previous.period.end_date or previous.period.instant_date
    if cur_date is None or prev_date is None or cur_date <= prev_date:
        return CalculationResult(
            metric=f"{metric_name} Growth",
            status="blocked",
            value=None,
            unit="%",
            formula=formula,
            inputs=inputs,
            errors=("Current period must be later than previous period.",),
        )

    try:
        value = percentage_change(current.value, previous.value)
    except (ValueError, TypeError, ZeroDivisionError) as exc:
        return CalculationResult(
            metric=f"{metric_name} Growth",
            status="blocked",
            value=None,
            unit="%",
            formula=formula,
            inputs=inputs,
            errors=(str(exc),),
        )

    return CalculationResult(
        metric=f"{metric_name} Growth",
        status="calculated",
        value=value,
        unit="%",
        formula=formula,
        inputs=inputs,
        errors=(),
    )
