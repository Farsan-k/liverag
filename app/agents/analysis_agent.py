
from __future__ import annotations

import re
from typing import Any

from app.agents.research_agent import ResearchPlan

from app.analysis.calculation_engine import (
    CalculationResult,
    calculate_current_ratio,
    calculate_debt_to_equity_ratio,
    calculate_free_cash_flow,
    calculate_gross_profit_margin,
    calculate_net_profit_margin,
    calculate_operating_profit_margin,
    calculate_period_growth,
    calculate_quick_ratio,
    calculate_return_on_assets,
    calculate_return_on_equity,
    calculate_revenue_growth,
    calculate_working_capital,
)
from app.analysis.financial_analyzer import (
    _build_total_debt_resolution,
    _resolve_duration_period,
    compare_companies,
    compare_periods,
)
from app.analysis.fact_selection import FactSelectionRequest
from app.analysis.query_service import (
    get_available_reporting_periods,
    resolve_fiscal_year_period,
    resolve_fiscal_quarter_period,
    resolve_instant_metric_from_database,
    resolve_metric_from_database,
)
from app.analysis.resolution import ResolutionResult


INSTANT_BALANCE_SHEET_METRICS = {
    "Total Assets",
    "Current Assets",
    "Non-current Assets",
    "Total Liabilities",
    "Current Liabilities",
    "Non-current Liabilities",
    "Total Equity",
    "Total Debt",
    "Long-Term Debt",
    "Short-Term Debt",
    "Cash and Cash Equivalents",
    "Inventory",
    "Accounts Receivable",
}


def _serialize_input(metric: Any) -> dict[str, Any]:
    """Convert a resolved financial metric into JSON-safe evidence."""

    return {
        "company": metric.company,
        "metric": metric.metric,
        "value": str(metric.value),
        "unit": metric.unit,
        "currency": metric.currency,
        "period": {
            "label": metric.period.label,
            "period_type": metric.period.period_type,
            "start_date": (
                metric.period.start_date.isoformat()
                if metric.period.start_date else None
            ),
            "end_date": (
                metric.period.end_date.isoformat()
                if metric.period.end_date else None
            ),
            "instant_date": (
                metric.period.instant_date.isoformat()
                if metric.period.instant_date else None
            ),
            "fiscal_year": getattr(
                metric.period, "fiscal_year", None
            ),
            "fiscal_period": getattr(
                metric.period, "fiscal_period", None
            ),
            "period_scope": getattr(
                metric.period, "period_scope", None
            ),
        },
        "source": metric.source.model_dump(mode="json"),
        "evidence": metric.evidence.model_dump(mode="json"),
        "dimensions": metric.dimensions,
    }


def _serialize_calculation(
    result: CalculationResult,
) -> dict[str, Any]:
    """Convert CalculationResult into a JSON-safe dictionary."""

    return {
        "metric": result.metric,
        "status": result.status,
        "value": (
            str(result.value)
            if result.value is not None else None
        ),
        "unit": result.unit,
        "formula": result.formula,
        "inputs": [
            _serialize_input(metric)
            for metric in result.inputs
        ],
        "errors": list(result.errors),
    }


def _blocked_result(
    metric: str,
    reason: str,
) -> dict[str, Any]:
    return {
        "metric": metric,
        "status": "blocked",
        "value": None,
        "unit": "%",
        "formula": None,
        "inputs": [],
        "errors": [reason],
    }


def _resolve_fact(
    company: str,
    metric: str,
    period: dict[str, Any],
    dimensions: dict[str, str] | None = None,
) -> ResolutionResult:
    """Resolve a financial fact for an exact reporting period.

    Explicit dimensions select a product, service, or segment fact.
    Without dimensions, the resolver selects consolidated facts.
    """

    requested_dimensions = dimensions or {}

    request = FactSelectionRequest(
        company=company,
        metric=metric,
        period_start=period["start_date"].isoformat(),
        period_end=period["end_date"].isoformat(),
        dimensions=requested_dimensions,
        consolidated_only=not bool(requested_dimensions),
    )

    return resolve_metric_from_database(request)


def _get_requested_periods(
    company: str,
    metric: str,
    requested_periods: list[str],
    period_scope: str | None = None,
) -> list[dict[str, Any]]:
    """
    Resolve explicitly requested annual or quarterly periods.

    Supported annual format:
        FY2026

    Supported quarterly formats:
        Q3 FY2026
        FY2026 Q3

    Quarterly periods require an explicit reporting scope.
    """

    periods = []

    quarter_pattern = re.compile(
        r"^(?:Q([1-4])\s*FY(\d{4})|FY(\d{4})\s*Q([1-4]))$",
        re.IGNORECASE,
    )

    for requested_period in requested_periods:
        normalized_period = requested_period.strip()

        quarter_match = quarter_pattern.fullmatch(
            normalized_period
        )

        if quarter_match:
            quarter = (
                quarter_match.group(1)
                or quarter_match.group(4)
            )

            fiscal_year = (
                quarter_match.group(2)
                or quarter_match.group(3)
            )

            if period_scope not in {"standalone", "ytd"}:
                raise ValueError(
                    f"Reporting scope must be explicitly specified "
                    f"for quarterly period {normalized_period}. "
                    "Choose standalone or ytd."
                )

            period = resolve_fiscal_quarter_period(
                company=company,
                metric=metric,
                fiscal_year=int(fiscal_year),
                fiscal_period=f"Q{quarter}",
                period_scope=period_scope,
            )

        else:
            annual_match = re.fullmatch(
                r"FY(\d{4})",
                normalized_period,
                flags=re.IGNORECASE,
            )

            if not annual_match:
                raise ValueError(
                    f"Unsupported reporting period: {normalized_period}"
                )

            period = resolve_fiscal_year_period(
                company=company,
                metric=metric,
                fiscal_year=normalized_period,
            )

        if period is None:
            raise ValueError(
                f"No reporting period found for "
                f"{normalized_period}."
            )

        periods.append(period)

    unique = {
        (
            period["start_date"],
            period["end_date"],
            period.get("period_scope"),
        ): period
        for period in periods
    }

    return sorted(
        unique.values(),
        key=lambda item: item["end_date"],
    )


def _get_latest_periods(
    company: str,
    metric: str,
    count: int,
) -> list[dict[str, Any]]:
    """Get the latest available consolidated reporting periods."""

    periods = get_available_reporting_periods(
        company=company,
        metric=metric,
    )

    if len(periods) < count:
        raise ValueError(
            f"Insufficient reporting periods for {metric}. "
            f"Required: {count}; available: {len(periods)}."
        )

    return sorted(
        periods[:count],
        key=lambda item: item["end_date"],
    )


def _get_growth_periods(
    company: str,
    requested_periods: list[str],
    period_scope: str | None = None,
    metric: str = "Revenue",
) -> tuple[dict[str, Any], dict[str, Any]]:
    """
    Identify current and previous periods for growth calculation.
    """

    if len(requested_periods) > 2:
        raise ValueError(
            f"{metric} growth currently supports two reporting "
            "periods per calculation."
        )

    if len(requested_periods) == 2:
        periods = _get_requested_periods(
            company=company,
            metric=metric,
            requested_periods=requested_periods,
            period_scope=period_scope,
        )

    elif len(requested_periods) == 1:
        current = _get_requested_periods(
            company=company,
            metric=metric,
            requested_periods=requested_periods,
            period_scope=period_scope,
        )[0]

        available = get_available_reporting_periods(
            company,
            metric,
        )

        previous_candidates = [
            period
            for period in available
            if (
                period["end_date"] < current["start_date"]
                and period["period_scope"] == current["period_scope"]
                and period["fiscal_period"] == current["fiscal_period"]
            )
        ]

        if not previous_candidates:
            raise ValueError(
                "No matching previous reporting period is "
                f"available for {metric.lower()} growth."
            )

        previous = max(
            previous_candidates,
            key=lambda item: item["end_date"],
        )

        periods = [previous, current]

    else:
        periods = _get_latest_periods(
            company,
            metric,
            2,
        )

    if len(periods) != 2:
        raise ValueError(
            f"{metric} growth requires exactly two reporting periods."
        )

    previous, current = periods

    if previous["period_scope"] != current["period_scope"]:
        raise ValueError(
            f"{metric} growth cannot compare different reporting scopes."
        )

    if previous["fiscal_period"] != current["fiscal_period"]:
        raise ValueError(
            f"Quarterly {metric.lower()} growth requires matching fiscal quarters."
        )

    return current, previous


def _get_fact_lookup_periods(
    company: str,
    metric: str,
    requested_periods: list[str],
    period_scope: str | None = None,
) -> list[dict[str, Any]]:
    """
    Resolve reporting periods for direct financial fact lookup.
    """

    if len(requested_periods) > 1:
        raise ValueError(
            "Direct fact lookup currently supports one requested "
            "reporting period at a time."
        )

    if requested_periods:
        requested = requested_periods[0].strip()

        quarter_pattern = re.compile(
            r"^(?:Q([1-4])\s*FY(\d{4})|FY(\d{4})\s*Q([1-4]))$",
            re.IGNORECASE,
        )

        quarter_match = quarter_pattern.fullmatch(requested)

        if quarter_match:
            quarter = (
                quarter_match.group(1)
                or quarter_match.group(4)
            )

            fiscal_year = int(
                quarter_match.group(2)
                or quarter_match.group(3)
            )

            available = get_available_reporting_periods(
                company=company,
                metric=metric,
            )

            matching = [
                period
                for period in available
                if (
                    period.get("fiscal_year") == fiscal_year
                    and period.get("fiscal_period") == f"Q{quarter}"
                    and period.get("period_scope") in {
                        "standalone",
                        "ytd",
                    }
                )
            ]

            if period_scope:
                matching = [
                    period
                    for period in matching
                    if period.get("period_scope") == period_scope
                ]

            if not matching:
                raise ValueError(
                    f"No matching records found for {requested}."
                )

            return sorted(
                matching,
                key=lambda item: item["start_date"],
            )

        return _get_requested_periods(
            company=company,
            metric=metric,
            requested_periods=requested_periods,
        )

    available = get_available_reporting_periods(
        company=company,
        metric=metric,
    )

    if not available:
        raise ValueError(
            f"No reporting periods are available for {metric}."
        )

    latest = max(
        available,
        key=lambda item: item["end_date"],
    )

    fiscal_year = latest.get("fiscal_year")
    fiscal_period = latest.get("fiscal_period")

    if fiscal_year is not None and fiscal_period is not None:
        matching = [
            period
            for period in available
            if (
                period.get("fiscal_year") == fiscal_year
                and period.get("fiscal_period") == fiscal_period
            )
        ]
    else:
        matching = [latest]

    if period_scope:
        matching = [
            period
            for period in matching
            if period.get("period_scope") == period_scope
        ]

    return sorted(
        matching,
        key=lambda item: item["start_date"],
    )


def _parse_single_fiscal_period(
    requested_periods: list[str],
) -> tuple[int | None, str | None]:
    if not requested_periods:
        return None, None
    p = requested_periods[0].strip()
    q_match = re.fullmatch(
        r"(?:Q([1-4])\s*FY(\d{4})|FY(\d{4})\s*Q([1-4]))",
        p,
        re.IGNORECASE,
    )
    if q_match:
        quarter = q_match.group(1) or q_match.group(4)
        fy = int(q_match.group(2) or q_match.group(3))
        return fy, f"Q{quarter}"
    fy_match = re.fullmatch(r"FY(\d{4})", p, re.IGNORECASE)
    if fy_match:
        return int(fy_match.group(1)), "FY"
    return None, None


def _lookup_financial_facts(
    company: str,
    metrics: list[str],
    requested_periods: list[str],
    period_scope: str | None = None,
    dimensions: dict[str, str] | None = None,
) -> dict[str, Any]:
    """
    Retrieve existing financial facts directly from PostgreSQL.
    Supports both duration (income/cash-flow) and instant (balance-sheet) metrics.
    """

    facts = []
    limitations = []

    for metric in metrics:
        if metric in INSTANT_BALANCE_SHEET_METRICS:
            fy, fp = _parse_single_fiscal_period(requested_periods)
            resolution = (
                _build_total_debt_resolution(company, fy, fp, None)
                if metric == "Total Debt" and not dimensions
                else resolve_instant_metric_from_database(
                    company=company,
                    metric=metric,
                    fiscal_year=fy,
                    fiscal_period=fp,
                    dimensions=dimensions,
                )
            )
            sel = resolution.selected
            facts.append(
                {
                    "company": company,
                    "metric": metric,
                    "status": resolution.status,
                    "reason": resolution.reason,
                    "reporting_period": (
                        {
                            "label": sel.period.label,
                            "fiscal_year": sel.period.fiscal_year,
                            "fiscal_period": sel.period.fiscal_period,
                            "period_scope": sel.period.period_scope,
                            "instant_date": (
                                sel.period.instant_date.isoformat()
                                if sel.period.instant_date else None
                            ),
                        }
                        if sel is not None
                        else {"label": requested_periods[0] if requested_periods else "Latest"}
                    ),
                    "value": _serialize_input(sel) if sel is not None else None,
                    "candidates": [_serialize_input(c) for c in resolution.candidates],
                    "duplicate_sources": [_serialize_input(c) for c in resolution.duplicate_sources],
                    "rejected_count": resolution.rejected_count,
                }
            )
            if resolution.status != "resolved":
                limitations.append(f"{metric}: {resolution.reason}")
            continue

        try:
            periods = _get_fact_lookup_periods(
                company=company,
                metric=metric,
                requested_periods=requested_periods,
                period_scope=period_scope,
            )

            for period in periods:
                resolution = _resolve_fact(
                    company=company,
                    metric=metric,
                    period=period,
                    dimensions=dimensions,
                )

                fact = {
                    "company": company,
                    "metric": metric,
                    "status": resolution.status,
                    "reason": resolution.reason,
                    "reporting_period": {
                        "label": (
                            period.get("period_label")
                            or period.get("fiscal_period")
                        ),
                        "fiscal_year": period.get("fiscal_year"),
                        "fiscal_period": period.get("fiscal_period"),
                        "period_scope": period.get("period_scope"),
                        "start_date": (
                            period["start_date"].isoformat()
                            if period.get("start_date") else None
                        ),
                        "end_date": (
                            period["end_date"].isoformat()
                            if period.get("end_date") else None
                        ),
                    },
                    "value": (
                        _serialize_input(resolution.selected)
                        if resolution.selected is not None
                        else None
                    ),
                    "candidates": [
                        _serialize_input(candidate)
                        for candidate in resolution.candidates
                    ],
                    "duplicate_sources": [
                        _serialize_input(candidate)
                        for candidate in resolution.duplicate_sources
                    ],
                    "rejected_count": resolution.rejected_count,
                }

                facts.append(fact)

                if resolution.status != "resolved":
                    limitations.append(
                        f"{metric}: {resolution.reason}"
                    )

        except (ValueError, TypeError) as exc:
            limitations.append(
                f"{metric}: {str(exc)}"
            )

    resolved_count = sum(
        1
        for fact in facts
        if fact["status"] == "resolved"
    )

    if facts and resolved_count == len(facts):
        overall_status = "resolved"

    elif resolved_count:
        overall_status = "partially_resolved"

    elif any(
        fact["status"] == "ambiguous"
        for fact in facts
    ):
        overall_status = "ambiguous"

    else:
        overall_status = "not_found"

    return {
        "summary": (
            f"Resolved {resolved_count} of {len(facts)} "
            "requested financial facts."
        ),
        "facts": facts,
        "fact_resolution_status": overall_status,
        "limitations": limitations,
    }


def _resolve_single_duration_period(
    company: str,
    requested_periods: list[str],
    period_scope: str | None = None,
) -> dict[str, Any]:
    if len(requested_periods) > 1:
        raise ValueError(
            "This calculation currently supports one reporting period per calculation."
        )
    if requested_periods:
        return _get_requested_periods(
            company=company,
            metric="Revenue",
            requested_periods=requested_periods,
            period_scope=period_scope,
        )[0]
    return _get_latest_periods(company, "Revenue", 1)[0]


def _calculate_net_profit_margin(
    company: str,
    requested_periods: list[str],
    period_scope: str | None = None,
) -> CalculationResult:
    """Calculate net profit margin for an annual or quarterly period."""
    period = _resolve_single_duration_period(
        company, requested_periods, period_scope
    )
    revenue = _resolve_fact(company, "Revenue", period)
    net_income = _resolve_fact(company, "Net Income", period)
    return calculate_net_profit_margin(net_income=net_income, revenue=revenue)


def _calculate_ratio_by_name(
    ratio_metric: str,
    company: str,
    requested_periods: list[str],
    period_scope: str | None = None,
) -> CalculationResult:
    """Calculate any supported Phase 4 financial ratio."""
    if ratio_metric == "Net Profit Margin":
        return _calculate_net_profit_margin(company, requested_periods, period_scope)

    if ratio_metric in {"Gross Profit Margin", "Operating Profit Margin", "Return on Assets", "Return on Equity"}:
        period = _resolve_single_duration_period(company, requested_periods, period_scope)
        fy = period.get("fiscal_year")
        fp = period.get("fiscal_period")
        end_dt = period.get("end_date")

        if ratio_metric == "Gross Profit Margin":
            return calculate_gross_profit_margin(
                _resolve_fact(company, "Gross Profit", period),
                _resolve_fact(company, "Revenue", period),
            )
        if ratio_metric == "Operating Profit Margin":
            return calculate_operating_profit_margin(
                _resolve_fact(company, "Operating Income", period),
                _resolve_fact(company, "Revenue", period),
            )
        if ratio_metric == "Return on Assets":
            return calculate_return_on_assets(
                _resolve_fact(company, "Net Income", period),
                resolve_instant_metric_from_database(
                    company, "Total Assets", fiscal_year=fy, fiscal_period=fp, instant_date=end_dt
                ),
            )
        return calculate_return_on_equity(
            _resolve_fact(company, "Net Income", period),
            resolve_instant_metric_from_database(
                company, "Total Equity", fiscal_year=fy, fiscal_period=fp, instant_date=end_dt
            ),
        )

    fy, fp = _parse_single_fiscal_period(requested_periods)
    if ratio_metric == "Current Ratio":
        return calculate_current_ratio(
            resolve_instant_metric_from_database(company, "Current Assets", fiscal_year=fy, fiscal_period=fp),
            resolve_instant_metric_from_database(company, "Current Liabilities", fiscal_year=fy, fiscal_period=fp),
        )
    if ratio_metric == "Quick Ratio":
        return calculate_quick_ratio(
            resolve_instant_metric_from_database(company, "Current Assets", fiscal_year=fy, fiscal_period=fp),
            resolve_instant_metric_from_database(company, "Inventory", fiscal_year=fy, fiscal_period=fp),
            resolve_instant_metric_from_database(company, "Current Liabilities", fiscal_year=fy, fiscal_period=fp),
        )
    if ratio_metric == "Debt to Equity Ratio":
        return calculate_debt_to_equity_ratio(
            _build_total_debt_resolution(company, fy, fp, None),
            resolve_instant_metric_from_database(company, "Total Equity", fiscal_year=fy, fiscal_period=fp),
        )
    raise ValueError(f"Unsupported ratio: {ratio_metric}")


def _calculate_revenue_growth(
    company: str,
    requested_periods: list[str],
    period_scope: str | None = None,
) -> CalculationResult:
    """Calculate revenue growth between two reporting periods."""

    current_period, previous_period = _get_growth_periods(
        company,
        requested_periods,
        period_scope,
        metric="Revenue",
    )

    current_revenue = _resolve_fact(
        company,
        "Revenue",
        current_period,
    )

    previous_revenue = _resolve_fact(
        company,
        "Revenue",
        previous_period,
    )

    return calculate_revenue_growth(
        current_revenue=current_revenue,
        previous_revenue=previous_revenue,
    )


def _calculate_free_cash_flow(
    company: str,
    requested_periods: list[str],
    period_scope: str | None = None,
) -> CalculationResult:
    period = _resolve_duration_period(
        company,
        "Operating Cash Flow",
        fiscal_year=_parse_single_fiscal_period(requested_periods)[0],
        fiscal_period=_parse_single_fiscal_period(requested_periods)[1],
        period_scope=period_scope,
    )
    if period is None:
        raise ValueError("No reporting period available for Free Cash Flow.")
    return calculate_free_cash_flow(
        _resolve_fact(company, "Operating Cash Flow", period),
        _resolve_fact(company, "Capital Expenditure", period),
    )


def _calculate_working_capital(
    company: str,
    requested_periods: list[str],
) -> CalculationResult:
    fy, fp = _parse_single_fiscal_period(requested_periods)
    return calculate_working_capital(
        resolve_instant_metric_from_database(company, "Current Assets", fiscal_year=fy, fiscal_period=fp),
        resolve_instant_metric_from_database(company, "Current Liabilities", fiscal_year=fy, fiscal_period=fp),
    )


def analyze_research_plan(
    plan: ResearchPlan,
) -> dict[str, Any]:
    """
    Execute financial fact lookups and deterministic Phase 4 financial
    calculations, statement analyses, and comparisons based on the Research Plan.
    """

    if not isinstance(plan, ResearchPlan):
        raise TypeError(
            "plan must be a ResearchPlan instance."
        )

    analysis: dict[str, Any] = {
        "summary": "",
        "facts": [],
        "fact_resolution_status": None,
        "calculations": [],
        "comparisons": [],
        "trends": [],
        "insights": [],
        "limitations": [],
    }

    companies = plan.companies or ([plan.company] if plan.company else [])
    primary_company = plan.company or (companies[0] if companies else None)

    if not primary_company:
        analysis["limitations"].append(
            "A company must be identified before financial "
            "facts can be retrieved or calculations performed."
        )
        return analysis

    # 1. Direct financial fact lookup
    if plan.intent == "fact_lookup":
        if not plan.metrics:
            analysis["limitations"].append(
                "No financial metric was identified for lookup."
            )
            return analysis

        return _lookup_financial_facts(
            company=primary_company,
            metrics=plan.metrics,
            requested_periods=plan.periods,
            period_scope=plan.period_scope,
            dimensions=plan.dimensions,
        )

    # 2. Multi-company comparison
    if len(companies) >= 2 and plan.analysis_type == "comparison":
        metrics_to_compare = plan.metrics or ["Revenue", "Net Income"]
        fy, fp = _parse_single_fiscal_period(plan.periods)
        comp_res = compare_companies(
            companies=companies,
            metrics=metrics_to_compare,
            fiscal_year=fy,
            fiscal_period=fp,
            period_scope=plan.period_scope,
        )
        analysis["comparisons"].append(comp_res)
        analysis["limitations"].extend(comp_res.get("limitations", []))
        analysis["summary"] = (
            f"Multi-company comparison completed for {', '.join(companies)}."
        )
        return analysis

    # 3. Preserve existing descriptive / non-calculation behaviour
    if not plan.requires_calculation:
        analysis["summary"] = (
            "The research plan does not require numerical calculations."
        )
        return analysis

    # 4. Execute deterministic calculations
    supported_ratios = [
        "Net Profit Margin",
        "Gross Profit Margin",
        "Operating Profit Margin",
        "Current Ratio",
        "Quick Ratio",
        "Debt to Equity Ratio",
        "Return on Assets",
        "Return on Equity",
    ]

    try:
        if plan.analysis_type == "ratio_analysis":
            requested_ratios = [m for m in plan.metrics if m in supported_ratios]
            if not requested_ratios:
                analysis["limitations"].append(
                    "The requested ratio is not currently supported."
                )
                return analysis

            for ratio_name in requested_ratios:
                result = _calculate_ratio_by_name(
                    ratio_metric=ratio_name,
                    company=primary_company,
                    requested_periods=plan.periods,
                    period_scope=plan.period_scope,
                )
                analysis["calculations"].append(_serialize_calculation(result))
                if not result.is_calculated:
                    analysis["limitations"].extend(result.errors)

            calculated_names = [
                c["metric"] for c in analysis["calculations"] if c["status"] == "calculated"
            ]
            if calculated_names:
                analysis["summary"] = f"{', '.join(calculated_names)} calculated successfully."
            return analysis

        if plan.analysis_type == "growth_analysis":
            if "Revenue" in plan.metrics:
                result = _calculate_revenue_growth(
                    company=primary_company,
                    requested_periods=plan.periods,
                    period_scope=plan.period_scope,
                )
            elif any(m in {"Net Income", "Operating Income", "Gross Profit", "Operating Cash Flow"} for m in plan.metrics):
                target_metric = next(
                    m for m in plan.metrics
                    if m in {"Net Income", "Operating Income", "Gross Profit", "Operating Cash Flow"}
                )
                curr_p, prev_p = _get_growth_periods(
                    primary_company, plan.periods, plan.period_scope, metric=target_metric
                )
                result = calculate_period_growth(
                    target_metric,
                    _resolve_fact(primary_company, target_metric, curr_p),
                    _resolve_fact(primary_company, target_metric, prev_p),
                )
            else:
                analysis["limitations"].append(
                    "Revenue growth is currently the only "
                    "supported growth calculation for the requested metric."
                )
                return analysis

        elif plan.analysis_type == "cash_flow_analysis":
            if "Free Cash Flow" in plan.metrics:
                result = _calculate_free_cash_flow(
                    company=primary_company,
                    requested_periods=plan.periods,
                    period_scope=plan.period_scope,
                )
            else:
                target_metric = plan.metrics[0] if plan.metrics else "Operating Cash Flow"
                trend_res = compare_periods(
                    company=primary_company,
                    metric=target_metric,
                    periods=plan.periods or None,
                    period_scope=plan.period_scope,
                )
                analysis["trends"].append(trend_res)
                for comp_item in trend_res.get("comparisons", []):
                    analysis["calculations"].append(comp_item["calculation"])
                analysis["limitations"].extend(trend_res.get("limitations", []))
                analysis["summary"] = f"{target_metric} cash flow trend analyzed."
                return analysis

        elif plan.analysis_type in {"trend_analysis", "comparison"}:
            target_metric = plan.metrics[0] if plan.metrics else "Revenue"
            trend_res = compare_periods(
                company=primary_company,
                metric=target_metric,
                periods=plan.periods or None,
                period_scope=plan.period_scope,
            )
            analysis["trends"].append(trend_res)
            for comp_item in trend_res.get("comparisons", []):
                analysis["calculations"].append(comp_item["calculation"])
            analysis["limitations"].extend(trend_res.get("limitations", []))
            analysis["summary"] = f"{target_metric} {plan.analysis_type.replace('_', ' ')} completed."
            return analysis

        elif "Working Capital" in plan.metrics:
            result = _calculate_working_capital(
                company=primary_company,
                requested_periods=plan.periods,
            )

        else:
            analysis["limitations"].append(
                f"Calculation type '{plan.analysis_type}' "
                "is not currently supported by the Analysis Agent."
            )
            return analysis

        calculation = _serialize_calculation(result)
        analysis["calculations"].append(calculation)

        if result.is_calculated:
            analysis["summary"] = (
                f"{result.metric} calculated successfully."
            )
        else:
            analysis["limitations"].extend(result.errors)

        return analysis

    except (ValueError, TypeError) as exc:
        analysis["limitations"].append(str(exc))
        return analysis
