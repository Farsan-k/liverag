
from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal, InvalidOperation
from typing import Any

from app.validation import (
    answer_currency_matches_context,
    answer_metric_numbers_match_context,
    answer_numbers_match_context,
)


SUPPORTED_FORMULAS = {
    "Net Profit Margin": "(Net Income / Revenue) × 100",
    "Gross Profit Margin": "(Gross Profit / Revenue) × 100",
    "Operating Profit Margin": "(Operating Income / Revenue) × 100",
    "Current Ratio": "Current Assets / Current Liabilities",
    "Quick Ratio": "(Current Assets - Inventory) / Current Liabilities",
    "Debt to Equity Ratio": "Total Debt / Total Equity",
    "Return on Assets": "(Net Income / Total Assets) × 100",
    "Return on Equity": "(Net Income / Total Equity) × 100",
    "Working Capital": "Current Assets - Current Liabilities",
    "Free Cash Flow": "Operating Cash Flow - Capital Expenditure",
    "Revenue Growth": (
        "((Current Revenue - Previous Revenue) "
        "/ Previous Revenue) × 100"
    ),
}

TOLERANCE = Decimal("1e-20")


def _decimal(value: Any, field: str) -> Decimal:
    """Convert a value to a finite Decimal."""

    if isinstance(value, bool):
        raise ValueError(f"{field} must be numeric.")

    try:
        result = Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError) as exc:
        raise ValueError(f"{field} is not a valid number.") from exc

    if not result.is_finite():
        raise ValueError(f"{field} must be finite.")

    return result


def _parse_date(value: Any, field: str) -> date:
    if not isinstance(value, str):
        raise ValueError(f"{field} is missing or invalid.")

    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise ValueError(f"{field} is not a valid ISO date.") from exc


def _validate_input_provenance(
    metric: dict[str, Any],
) -> list[str]:
    errors = []

    source = metric.get("source")
    evidence = metric.get("evidence")

    if not isinstance(source, dict):
        return ["Input is missing source provenance."]

    if not source.get("source_type"):
        errors.append("Input is missing its source type.")

    if source.get("source_document_id") is None:
        errors.append("Input is missing its source document ID.")

    if not isinstance(evidence, dict):
        errors.append("Input is missing its evidence record.")

    if metric.get("dimensions"):
        errors.append(
            "Dimensional financial facts are not accepted "
            "for consolidated calculations."
        )

    return errors


def _validate_common_inputs(
    inputs: list[dict[str, Any]],
    expected_count: int = 2,
) -> list[str]:
    errors = []

    if len(inputs) != expected_count:
        return [f"Exactly {expected_count} financial inputs are required."]

    if not all(isinstance(item, dict) for item in inputs):
        return ["Financial inputs must be dictionaries."]

    companies = {
        str(item.get("company") or "").strip().casefold()
        for item in inputs
    }

    if "" in companies or len(companies) != 1:
        errors.append(
            "Inputs must belong to the same identified company."
        )

    currencies = {
        str(item.get("currency") or "").strip().upper()
        for item in inputs
    }

    if "" in currencies or len(currencies) != 1:
        errors.append(
            "Inputs must use the same identified currency."
        )

    units = {
        str(item.get("unit") or "").strip().casefold().replace("iso4217:", "")
        for item in inputs
    }

    if "" in units or len(units) != 1:
        errors.append(
            "Inputs must use the same identified unit."
        )

    for item in inputs:
        errors.extend(_validate_input_provenance(item))

    return errors


def _validate_same_period(
    first: dict[str, Any],
    second: dict[str, Any],
    *,
    require_duration: bool = True,
) -> list[str]:
    errors = []

    first_period = first.get("period")
    second_period = second.get("period")

    if not isinstance(first_period, dict) or not isinstance(
        second_period, dict
    ):
        return ["Reporting period metadata is missing."]

    if first_period != second_period:
        errors.append(
            "Calculation inputs must belong to the same reporting period."
        )

    if require_duration and first_period.get("period_type") != "duration":
        errors.append(
            "This calculation requires duration reporting periods."
        )

    return errors


def _verify_net_profit_margin(
    calculation: dict[str, Any],
) -> list[str]:
    errors = []

    inputs = calculation.get("inputs")

    if not isinstance(inputs, list) or len(inputs) != 2:
        return ["Net profit margin requires two financial inputs."]

    by_metric = {
        item.get("metric"): item
        for item in inputs
        if isinstance(item, dict)
    }

    net_income = by_metric.get("Net Income")
    revenue = by_metric.get("Revenue")

    if net_income is None or revenue is None:
        return [
            "Net profit margin requires Net Income and Revenue inputs."
        ]

    errors.extend(_validate_common_inputs(inputs))
    errors.extend(_validate_same_period(net_income, revenue))

    try:
        profit_value = _decimal(
            net_income.get("value"),
            "Net Income",
        )
        revenue_value = _decimal(
            revenue.get("value"),
            "Revenue",
        )

        if revenue_value <= 0:
            errors.append(
                "Revenue must be positive to calculate net profit margin."
            )
        else:
            expected = (
                profit_value / revenue_value
            ) * Decimal("100")

            reported = _decimal(
                calculation.get("value"),
                "Calculation result",
            )

            if abs(expected - reported) > TOLERANCE:
                errors.append(
                    "Reported net profit margin does not match "
                    "the independently verified result."
                )

    except ValueError as exc:
        errors.append(str(exc))

    return errors



def _verify_revenue_growth(
    calculation: dict[str, Any],
) -> list[str]:
    errors = []

    inputs = calculation.get("inputs")

    if not isinstance(inputs, list) or len(inputs) != 2:
        return ["Revenue growth requires two financial inputs."]

    current, previous = inputs

    if not isinstance(current, dict) or not isinstance(previous, dict):
        return ["Revenue growth inputs are invalid."]

    if current.get("metric") != "Revenue":
        errors.append("Current input must be Revenue.")

    if previous.get("metric") != "Revenue":
        errors.append("Previous input must be Revenue.")

    errors.extend(_validate_common_inputs(inputs))

    try:
        current_period = current.get("period") or {}
        previous_period = previous.get("period") or {}

        if (
            current_period.get("period_type") != "duration"
            or previous_period.get("period_type") != "duration"
        ):
            errors.append(
                "Revenue growth requires duration reporting periods."
            )

        current_start = _parse_date(
            current_period.get("start_date"),
            "Current period start date",
        )
        current_end = _parse_date(
            current_period.get("end_date"),
            "Current period end date",
        )
        previous_start = _parse_date(
            previous_period.get("start_date"),
            "Previous period start date",
        )
        previous_end = _parse_date(
            previous_period.get("end_date"),
            "Previous period end date",
        )

        if current_start > current_end:
            errors.append("Current reporting period dates are invalid.")

        if previous_start > previous_end:
            errors.append("Previous reporting period dates are invalid.")

        current_duration = current_end - current_start
        previous_duration = previous_end - previous_start

        if abs(current_duration - previous_duration) > timedelta(days=1):
            errors.append(
                "Revenue growth requires comparable reporting periods."
            )

        fiscal_fields = (
            "fiscal_year",
            "fiscal_period",
            "period_scope",
        )

        has_fiscal_metadata = any(
            current_period.get(field) is not None
            or previous_period.get(field) is not None
            for field in fiscal_fields
        )

        if has_fiscal_metadata:
            current_fy = current_period.get("fiscal_year")
            previous_fy = previous_period.get("fiscal_year")

            current_fiscal_period = current_period.get("fiscal_period")
            previous_fiscal_period = previous_period.get("fiscal_period")

            current_scope = current_period.get("period_scope")
            previous_scope = previous_period.get("period_scope")

            if (
                not isinstance(current_fy, int)
                or isinstance(current_fy, bool)
                or not isinstance(previous_fy, int)
                or isinstance(previous_fy, bool)
            ):
                errors.append(
                    "Fiscal year metadata is missing or invalid."
                )

            elif current_fy != previous_fy + 1:
                errors.append(
                    "Revenue growth requires consecutive fiscal years."
                )

            if current_fiscal_period != previous_fiscal_period:
                errors.append(
                    "Revenue growth requires matching fiscal periods."
                )

            if current_fiscal_period in {"Q1", "Q2", "Q3", "Q4"}:
                if current_scope not in {"standalone", "ytd"}:
                    errors.append(
                        "Quarterly revenue growth requires a valid period scope."
                    )

                if current_scope != previous_scope:
                    errors.append(
                        "Revenue growth requires matching quarterly period scopes."
                    )

            elif current_fiscal_period == "FY":
                if (
                    current_scope != "annual"
                    or previous_scope != "annual"
                ):
                    errors.append(
                        "Annual revenue growth requires annual period scopes."
                    )

            else:
                errors.append(
                    "Unsupported fiscal period for revenue growth."
                )

        else:
            if current_start != previous_end + timedelta(days=1):
                errors.append(
                    "Revenue growth requires consecutive reporting periods."
                )

        if current_end <= previous_end:
            errors.append(
                "Current revenue must belong to a later reporting period."
            )

        current_value = _decimal(
            current.get("value"),
            "Current revenue",
        )
        previous_value = _decimal(
            previous.get("value"),
            "Previous revenue",
        )

        if current_value < 0:
            errors.append("Current revenue cannot be negative.")

        if previous_value <= 0:
            errors.append(
                "Previous revenue must be positive to calculate growth."
            )

        if previous_value > 0 and current_value >= 0:
            expected = (
                (current_value - previous_value) / previous_value
            ) * Decimal("100")

            reported = _decimal(
                calculation.get("value"),
                "Calculation result",
            )

            if abs(expected - reported) > TOLERANCE:
                errors.append(
                    "Reported revenue growth does not match "
                    "the independently verified result."
                )

    except ValueError as exc:
        errors.append(str(exc))

    return errors


def _verify_phase4_calculation(
    metric: str,
    calculation: dict[str, Any],
) -> list[str]:
    """Independently verify Phase 4 ratios, working capital, FCF, and metric growth."""
    inputs = calculation.get("inputs") or []
    errors: list[str] = []

    if metric == "Quick Ratio":
        errors.extend(_validate_common_inputs(inputs, expected_count=3))
        if errors:
            return errors
        errors.extend(_validate_same_period(inputs[0], inputs[1], require_duration=False))
        errors.extend(_validate_same_period(inputs[0], inputs[2], require_duration=False))
        try:
            ca = _decimal(inputs[0].get("value"), "Current Assets")
            inv = _decimal(inputs[1].get("value"), "Inventory")
            cl = _decimal(inputs[2].get("value"), "Current Liabilities")
            if cl <= 0:
                errors.append("Current liabilities must be positive.")
            else:
                expected = (ca - inv) / cl
                reported = _decimal(calculation.get("value"), "Quick Ratio")
                if abs(expected - reported) > TOLERANCE:
                    errors.append("Reported Quick Ratio does not match verified calculation.")
        except ValueError as exc:
            errors.append(str(exc))
        return errors

    errors.extend(_validate_common_inputs(inputs, expected_count=2))
    if errors:
        return errors

    first, second = inputs[0], inputs[1]
    try:
        v1 = _decimal(first.get("value"), first.get("metric") or "Input 1")
        v2 = _decimal(second.get("value"), second.get("metric") or "Input 2")
        reported = _decimal(calculation.get("value"), metric)

        if metric in {"Gross Profit Margin", "Operating Profit Margin"}:
            errors.extend(_validate_same_period(first, second, require_duration=True))
            if v2 <= 0:
                errors.append("Revenue must be positive.")
            else:
                expected = (v1 / v2) * Decimal("100")
                if abs(expected - reported) > TOLERANCE:
                    errors.append(f"Reported {metric} does not match verified calculation.")

        elif metric in {"Current Ratio", "Debt to Equity Ratio"}:
            errors.extend(_validate_same_period(first, second, require_duration=False))
            if v2 <= 0:
                errors.append("Denominator must be positive.")
            else:
                expected = v1 / v2
                if abs(expected - reported) > TOLERANCE:
                    errors.append(f"Reported {metric} does not match verified calculation.")

        elif metric in {"Return on Assets", "Return on Equity"}:
            p1 = first.get("period") or {}
            p2 = second.get("period") or {}
            if p1.get("period_type") != "duration" or p2.get("period_type") != "instant":
                errors.append(f"{metric} requires duration income and instant balance-sheet periods.")
            elif p1.get("end_date") != p2.get("instant_date"):
                errors.append(f"{metric} requires matching duration end date and instant balance date.")
            if v2 <= 0:
                errors.append("Balance-sheet denominator must be positive.")
            else:
                expected = (v1 / v2) * Decimal("100")
                if abs(expected - reported) > TOLERANCE:
                    errors.append(f"Reported {metric} does not match verified calculation.")

        elif metric in {"Working Capital", "Free Cash Flow"}:
            require_dur = metric == "Free Cash Flow"
            errors.extend(_validate_same_period(first, second, require_duration=require_dur))
            expected = v1 - v2
            if abs(expected - reported) > TOLERANCE:
                errors.append(f"Reported {metric} does not match verified calculation.")

        elif metric.endswith(" Growth"):
            if v2 == 0:
                errors.append("Previous value cannot be zero for growth calculation.")
            else:
                expected = ((v1 - v2) / abs(v2)) * Decimal("100")
                if abs(expected - reported) > TOLERANCE:
                    errors.append(f"Reported {metric} does not match verified calculation.")

    except ValueError as exc:
        errors.append(str(exc))

    return errors


def verify_analysis(
    analysis: dict[str, Any],
) -> dict[str, Any]:
    """
    Independently verify Analysis Agent calculations.
    """

    if not isinstance(analysis, dict):
        raise TypeError("analysis must be a dictionary.")

    calculations = analysis.get("calculations", [])

    if not isinstance(calculations, list):
        raise TypeError("analysis.calculations must be a list.")

    # Multi-company comparisons or trend analyses without calculations can still
    # carry verified comparisons when no calculation errors occurred.
    if not calculations:
        if analysis.get("comparisons"):
            return {
                "verified": True,
                "errors": [],
                "calculations": [],
            }
        return {
            "verified": False,
            "errors": [
                "No financial calculations were provided for verification."
            ],
            "calculations": [],
        }

    verified_calculations = []
    overall_errors = []

    for calculation in calculations:
        if not isinstance(calculation, dict):
            errors = ["Calculation entry must be a dictionary."]
            verified_calculations.append({
                "metric": "Unknown",
                "verified": False,
                "errors": errors,
            })
            overall_errors.extend(errors)
            continue

        metric = calculation.get("metric", "Unknown")
        errors = []

        if calculation.get("status") != "calculated":
            errors.append(
                "Calculation was not successfully completed."
            )

        expected_formula = SUPPORTED_FORMULAS.get(metric)
        is_generic_growth = isinstance(metric, str) and metric.endswith(" Growth") and metric != "Revenue Growth"

        if expected_formula is None and not is_generic_growth:
            errors.append(
                f"Unsupported calculation metric: {metric}."
            )
        elif expected_formula is not None and calculation.get("formula") != expected_formula:
            errors.append(
                "Calculation formula does not match the approved formula."
            )

        expected_unit = calculation.get("unit")
        if metric in {
            "Net Profit Margin", "Gross Profit Margin", "Operating Profit Margin",
            "Return on Assets", "Return on Equity", "Revenue Growth",
        } or is_generic_growth:
            if expected_unit != "%":
                errors.append(
                    "The calculation result must use percentage units."
                )
        elif metric in {"Current Ratio", "Quick Ratio", "Debt to Equity Ratio"}:
            if expected_unit != "x":
                errors.append("The ratio result must use 'x' units.")

        if metric == "Net Profit Margin":
            errors.extend(_verify_net_profit_margin(calculation))
        elif metric == "Revenue Growth":
            errors.extend(_verify_revenue_growth(calculation))
        elif expected_formula is not None or is_generic_growth:
            errors.extend(_verify_phase4_calculation(metric, calculation))

        item_verified = len(errors) == 0

        verified_calculations.append({
            "metric": metric,
            "verified": item_verified,
            "errors": errors,
        })

        overall_errors.extend(
            f"{metric}: {error}"
            for error in errors
        )

    return {
        "verified": (
            bool(verified_calculations)
            and all(
                item["verified"]
                for item in verified_calculations
            )
        ),
        "errors": overall_errors,
        "calculations": verified_calculations,
    }


def verify_rag_answer(
    *,
    question: str,
    answer: str,
    context: str,
    conflicts: list[dict[str, Any]] | None = None,
    require_metric_numbers: bool = True,
) -> dict[str, Any]:
    """
    Verify a descriptive / RAG-generated answer against retrieved evidence.
    Checks numeric grounding, metric alignment, currency alignment, and conflicts.
    """
    errors: list[str] = []
    warnings: list[str] = []

    if not answer or not answer.strip():
        return {
            "verified": False,
            "errors": ["Generated answer is empty."],
            "warnings": [],
        }

    if not answer_numbers_match_context(answer, context):
        errors.append("Answer contains numeric values unsupported by retrieved evidence.")

    if require_metric_numbers and not answer_metric_numbers_match_context(question, answer, context):
        errors.append("Answer metric figures do not match retrieved evidence.")

    if not answer_currency_matches_context(answer, context):
        errors.append("Answer currency values do not match retrieved evidence.")

    for conflict in conflicts or []:
        warnings.append(conflict.get("message", "Conflicting evidence detected across sources."))

    return {
        "verified": len(errors) == 0,
        "errors": errors,
        "warnings": warnings,
    }
