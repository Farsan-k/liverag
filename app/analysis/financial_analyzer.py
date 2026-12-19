"""Comprehensive deterministic financial analysis engine built on structured metrics."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
import re
from typing import Any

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
from app.analysis.calculations import cagr, percentage_change
from app.analysis.fact_selection import FactSelectionRequest
from app.analysis.query_service import (
    _resolve_company_identity,
    get_available_reporting_periods,
    resolve_fiscal_quarter_period,
    resolve_fiscal_year_period,
    resolve_instant_metric_from_database,
    resolve_metric_from_database,
)
from app.analysis.resolution import ResolutionResult
from app.analysis.schemas import (
    FinancialEvidence,
    FinancialMetric,
    ReportingPeriod,
    SourceProvenance,
)
from app.crud import get_financial_metrics


def _serialize_metric(metric: FinancialMetric) -> dict[str, Any]:
    return {
        "company": metric.company,
        "metric": metric.metric,
        "value": str(metric.value),
        "unit": metric.unit,
        "currency": metric.currency,
        "period": {
            "label": metric.period.label,
            "period_type": metric.period.period_type,
            "start_date": metric.period.start_date.isoformat() if metric.period.start_date else None,
            "end_date": metric.period.end_date.isoformat() if metric.period.end_date else None,
            "instant_date": metric.period.instant_date.isoformat() if metric.period.instant_date else None,
            "fiscal_year": metric.period.fiscal_year,
            "fiscal_period": metric.period.fiscal_period,
            "period_scope": metric.period.period_scope,
        },
        "source": metric.source.model_dump(mode="json"),
        "evidence": metric.evidence.model_dump(mode="json"),
        "dimensions": metric.dimensions,
    }


def _serialize_calc(result: CalculationResult) -> dict[str, Any]:
    return {
        "metric": result.metric,
        "status": result.status,
        "value": str(result.value) if result.value is not None else None,
        "unit": result.unit,
        "formula": result.formula,
        "inputs": [_serialize_metric(m) for m in result.inputs],
        "errors": list(result.errors),
    }


def _resolve_duration_period(
    company: str,
    metric: str,
    fiscal_year: int | None = None,
    fiscal_period: str | None = None,
    period_scope: str | None = None,
) -> dict[str, Any] | None:
    if fiscal_period and fiscal_period.upper() in {"Q1", "Q2", "Q3", "Q4"}:
        if fiscal_year is None:
            available = get_available_reporting_periods(company, metric)
            matches = [
                p for p in available
                if p.get("fiscal_period") == fiscal_period.upper()
                and (period_scope is None or p.get("period_scope") == period_scope)
            ]
            return matches[0] if matches else None
        scope = period_scope or "standalone"
        return resolve_fiscal_quarter_period(
            company=company,
            metric=metric,
            fiscal_year=fiscal_year,
            fiscal_period=fiscal_period.upper(),
            period_scope=scope,
        )

    if fiscal_year is not None:
        return resolve_fiscal_year_period(
            company=company,
            metric=metric,
            fiscal_year=f"FY{fiscal_year}",
        )

    available = get_available_reporting_periods(company, metric)
    annual = [
        p for p in available
        if p.get("fiscal_period") == "FY" or p.get("period_scope") == "annual"
    ]
    if annual:
        return annual[0]
    return available[0] if available else None


def _resolve_duration_metric(
    company: str,
    metric: str,
    period: dict[str, Any] | None,
) -> ResolutionResult:
    if period is None:
        return ResolutionResult(
            status="not_found",
            selected=None,
            candidates=(),
            duplicate_sources=(),
            rejected_count=0,
            reason=f"No reporting period available for {metric}.",
        )
    return resolve_metric_from_database(
        FactSelectionRequest(
            company=company,
            metric=metric,
            period_start=period["start_date"].isoformat(),
            period_end=period["end_date"].isoformat(),
            consolidated_only=True,
        )
    )


def _extract_resolved_map(
    resolutions: dict[str, ResolutionResult],
) -> tuple[dict[str, dict[str, Any]], list[str]]:
    metrics_out: dict[str, dict[str, Any]] = {}
    limitations: list[str] = []
    for name, res in resolutions.items():
        if res.is_resolved and res.selected is not None:
            metrics_out[name] = _serialize_metric(res.selected)
        else:
            limitations.append(f"{name}: {res.reason}")
    return metrics_out, limitations


def analyze_income_statement(
    company: str,
    fiscal_year: int | None = None,
    fiscal_period: str | None = None,
    period_scope: str | None = None,
) -> dict[str, Any]:
    """Analyze revenue, costs, gross/operating/net profit, expenses, and margins."""
    identity = _resolve_company_identity(company)
    if identity["status"] != "resolved":
        return {
            "company": company,
            "status": identity["status"],
            "period": None,
            "metrics": {},
            "calculations": {},
            "limitations": [identity["reason"]],
        }

    canonical = identity["canonical_name"]
    period = _resolve_duration_period(
        canonical,
        "Revenue",
        fiscal_year=fiscal_year,
        fiscal_period=fiscal_period,
        period_scope=period_scope,
    )
    if period is None:
        return {
            "company": canonical,
            "status": "not_found",
            "period": None,
            "metrics": {},
            "calculations": {},
            "limitations": ["No matching income-statement reporting period found."],
        }

    metric_names = [
        "Revenue",
        "Cost of Revenue",
        "Gross Profit",
        "Operating Expenses",
        "Research and Development Expenses",
        "Operating Income",
        "Net Income",
    ]
    resolutions = {
        m: _resolve_duration_metric(canonical, m, period)
        for m in metric_names
    }
    metrics_out, limitations = _extract_resolved_map(resolutions)

    calculations: dict[str, dict[str, Any]] = {}
    gross_margin_res = calculate_gross_profit_margin(
        resolutions["Gross Profit"], resolutions["Revenue"]
    )
    calculations["gross_profit_margin"] = _serialize_calc(gross_margin_res)

    op_margin_res = calculate_operating_profit_margin(
        resolutions["Operating Income"], resolutions["Revenue"]
    )
    calculations["operating_profit_margin"] = _serialize_calc(op_margin_res)

    net_margin_res = calculate_net_profit_margin(
        resolutions["Net Income"], resolutions["Revenue"]
    )
    calculations["net_profit_margin"] = _serialize_calc(net_margin_res)

    # Revenue growth vs prior matching fiscal year/quarter if available
    available_rev = get_available_reporting_periods(canonical, "Revenue")
    prior_candidates = [
        p for p in available_rev
        if p["end_date"] < period["start_date"]
        and p.get("fiscal_period") == period.get("fiscal_period")
        and p.get("period_scope") == period.get("period_scope")
    ]
    if prior_candidates:
        prior_period = max(prior_candidates, key=lambda item: item["end_date"])
        prior_rev = _resolve_duration_metric(canonical, "Revenue", prior_period)
        rev_growth = calculate_revenue_growth(resolutions["Revenue"], prior_rev)
        calculations["revenue_growth"] = _serialize_calc(rev_growth)

    return {
        "company": canonical,
        "status": "completed" if metrics_out else "not_found",
        "period": {
            "fiscal_year": period.get("fiscal_year"),
            "fiscal_period": period.get("fiscal_period"),
            "period_scope": period.get("period_scope"),
            "start_date": period["start_date"].isoformat(),
            "end_date": period["end_date"].isoformat(),
        },
        "metrics": metrics_out,
        "calculations": calculations,
        "limitations": limitations,
    }


def _build_total_debt_resolution(
    company: str,
    fiscal_year: int | None,
    fiscal_period: str | None,
    instant_date: date | None,
) -> ResolutionResult:
    """Resolve Total Debt directly or sum Short-Term + Long-Term Debt when compatible."""
    direct = resolve_instant_metric_from_database(
        company,
        "Total Debt",
        fiscal_year=fiscal_year,
        fiscal_period=fiscal_period,
        instant_date=instant_date,
    )
    if direct.is_resolved:
        return direct

    short_term = resolve_instant_metric_from_database(
        company,
        "Short-Term Debt",
        fiscal_year=fiscal_year,
        fiscal_period=fiscal_period,
        instant_date=instant_date,
    )
    long_term = resolve_instant_metric_from_database(
        company,
        "Long-Term Debt",
        fiscal_year=fiscal_year,
        fiscal_period=fiscal_period,
        instant_date=instant_date,
    )

    if short_term.is_resolved and long_term.is_resolved:
        st = short_term.selected
        lt = long_term.selected
        assert st is not None and lt is not None
        if (
            st.currency == lt.currency
            and st.unit == lt.unit
            and st.period.instant_date == lt.period.instant_date
        ):
            combined = FinancialMetric(
                company=st.company,
                metric="Total Debt",
                value=st.value + lt.value,
                unit=st.unit,
                currency=st.currency,
                period=st.period,
                source=SourceProvenance(
                    source_type=st.source.source_type,
                    source_document_id=st.source.source_document_id,
                    filename=st.source.filename,
                    source_reference="Short-Term Debt + Long-Term Debt",
                ),
                evidence=FinancialEvidence(
                    text=f"{st.value} + {lt.value}",
                    original_label="Derived Total Debt",
                    extraction_method="sum_of_debt_components",
                ),
                dimensions={},
            )
            return ResolutionResult(
                status="resolved",
                selected=combined,
                candidates=(combined,),
                duplicate_sources=(),
                rejected_count=0,
                reason="Total Debt computed from Short-Term Debt and Long-Term Debt.",
            )

    if long_term.is_resolved and long_term.selected is not None:
        return long_term
    return direct


def analyze_balance_sheet(
    company: str,
    fiscal_year: int | None = None,
    fiscal_period: str | None = None,
    instant_date: date | None = None,
) -> dict[str, Any]:
    """Analyze assets, liabilities, equity, debt, working capital, and accounting equation."""
    identity = _resolve_company_identity(company)
    if identity["status"] != "resolved":
        return {
            "company": company,
            "status": identity["status"],
            "as_of_date": None,
            "metrics": {},
            "calculations": {},
            "limitations": [identity["reason"]],
        }

    canonical = identity["canonical_name"]
    metric_names = [
        "Total Assets",
        "Current Assets",
        "Non-current Assets",
        "Total Liabilities",
        "Current Liabilities",
        "Non-current Liabilities",
        "Total Equity",
        "Cash and Cash Equivalents",
        "Inventory",
        "Short-Term Debt",
        "Long-Term Debt",
    ]
    resolutions = {
        m: resolve_instant_metric_from_database(
            canonical,
            m,
            fiscal_year=fiscal_year,
            fiscal_period=fiscal_period,
            instant_date=instant_date,
        )
        for m in metric_names
    }
    resolutions["Total Debt"] = _build_total_debt_resolution(
        canonical,
        fiscal_year=fiscal_year,
        fiscal_period=fiscal_period,
        instant_date=instant_date,
    )

    metrics_out, limitations = _extract_resolved_map(resolutions)

    as_of = None
    for m in ("Total Assets", "Total Equity", "Current Assets"):
        if resolutions[m].is_resolved and resolutions[m].selected is not None:
            dt = resolutions[m].selected.period.instant_date
            if dt is not None:
                as_of = dt.isoformat()
                break

    calculations: dict[str, dict[str, Any]] = {}
    wc_res = calculate_working_capital(
        resolutions["Current Assets"], resolutions["Current Liabilities"]
    )
    calculations["working_capital"] = _serialize_calc(wc_res)

    de_res = calculate_debt_to_equity_ratio(
        resolutions["Total Debt"], resolutions["Total Equity"]
    )
    calculations["debt_to_equity_ratio"] = _serialize_calc(de_res)

    # Accounting equation check
    accounting_check = None
    if (
        resolutions["Total Assets"].is_resolved
        and resolutions["Total Liabilities"].is_resolved
        and resolutions["Total Equity"].is_resolved
    ):
        a = resolutions["Total Assets"].selected
        l = resolutions["Total Liabilities"].selected
        e = resolutions["Total Equity"].selected
        assert a and l and e
        diff = a.value - (l.value + e.value)
        accounting_check = {
            "balanced": diff == Decimal("0"),
            "assets": str(a.value),
            "liabilities_plus_equity": str(l.value + e.value),
            "difference": str(diff),
        }

    return {
        "company": canonical,
        "status": "completed" if metrics_out else "not_found",
        "as_of_date": as_of,
        "metrics": metrics_out,
        "calculations": calculations,
        "accounting_equation": accounting_check,
        "limitations": limitations,
    }


def analyze_cash_flow(
    company: str,
    fiscal_year: int | None = None,
    fiscal_period: str | None = None,
    period_scope: str | None = None,
) -> dict[str, Any]:
    """Analyze operating, investing, financing cash flows, CapEx, Free Cash Flow, and trends."""
    identity = _resolve_company_identity(company)
    if identity["status"] != "resolved":
        return {
            "company": company,
            "status": identity["status"],
            "period": None,
            "metrics": {},
            "calculations": {},
            "trends": [],
            "limitations": [identity["reason"]],
        }

    canonical = identity["canonical_name"]
    period = _resolve_duration_period(
        canonical,
        "Operating Cash Flow",
        fiscal_year=fiscal_year,
        fiscal_period=fiscal_period,
        period_scope=period_scope,
    )
    if period is None:
        return {
            "company": canonical,
            "status": "not_found",
            "period": None,
            "metrics": {},
            "calculations": {},
            "trends": [],
            "limitations": ["No matching cash-flow reporting period found."],
        }

    metric_names = [
        "Operating Cash Flow",
        "Investing Cash Flow",
        "Financing Cash Flow",
        "Capital Expenditure",
    ]
    resolutions = {
        m: _resolve_duration_metric(canonical, m, period)
        for m in metric_names
    }
    metrics_out, limitations = _extract_resolved_map(resolutions)

    calculations: dict[str, dict[str, Any]] = {}
    fcf_res = calculate_free_cash_flow(
        resolutions["Operating Cash Flow"],
        resolutions["Capital Expenditure"],
    )
    calculations["free_cash_flow"] = _serialize_calc(fcf_res)

    # Multi-year annual cash flow trend
    annual_periods = sorted(
        [
            p for p in get_available_reporting_periods(canonical, "Operating Cash Flow")
            if p.get("fiscal_period") == "FY" or p.get("period_scope") == "annual"
        ],
        key=lambda p: p["end_date"],
    )
    trends = []
    for p in annual_periods:
        ocf = _resolve_duration_metric(canonical, "Operating Cash Flow", p)
        capex = _resolve_duration_metric(canonical, "Capital Expenditure", p)
        fcf = calculate_free_cash_flow(ocf, capex)
        if ocf.is_resolved and ocf.selected is not None:
            trends.append(
                {
                    "fiscal_year": p.get("fiscal_year"),
                    "end_date": p["end_date"].isoformat(),
                    "operating_cash_flow": str(ocf.selected.value),
                    "capital_expenditure": (
                        str(capex.selected.value)
                        if capex.is_resolved and capex.selected
                        else None
                    ),
                    "free_cash_flow": (
                        str(fcf.value) if fcf.is_calculated else None
                    ),
                    "currency": ocf.selected.currency,
                }
            )

    return {
        "company": canonical,
        "status": "completed" if metrics_out else "not_found",
        "period": {
            "fiscal_year": period.get("fiscal_year"),
            "fiscal_period": period.get("fiscal_period"),
            "period_scope": period.get("period_scope"),
            "start_date": period["start_date"].isoformat(),
            "end_date": period["end_date"].isoformat(),
        },
        "metrics": metrics_out,
        "calculations": calculations,
        "trends": trends,
        "limitations": limitations,
    }


def analyze_financial_ratios(
    company: str,
    fiscal_year: int | None = None,
    fiscal_period: str | None = None,
    period_scope: str | None = None,
) -> dict[str, Any]:
    """Compute all 8 Phase 4 financial ratios with strict period, currency, and unit checks."""
    identity = _resolve_company_identity(company)
    if identity["status"] != "resolved":
        return {
            "company": company,
            "status": identity["status"],
            "ratios": {},
            "limitations": [identity["reason"]],
        }

    canonical = identity["canonical_name"]
    duration_period = _resolve_duration_period(
        canonical,
        "Revenue",
        fiscal_year=fiscal_year,
        fiscal_period=fiscal_period,
        period_scope=period_scope,
    )

    rev = _resolve_duration_metric(canonical, "Revenue", duration_period)
    gp = _resolve_duration_metric(canonical, "Gross Profit", duration_period)
    op_inc = _resolve_duration_metric(canonical, "Operating Income", duration_period)
    ni = _resolve_duration_metric(canonical, "Net Income", duration_period)

    target_instant_date = (
        duration_period["end_date"] if duration_period else None
    )
    target_fy = duration_period.get("fiscal_year") if duration_period else fiscal_year
    target_fp = duration_period.get("fiscal_period") if duration_period else fiscal_period

    ca = resolve_instant_metric_from_database(
        canonical, "Current Assets", fiscal_year=target_fy, fiscal_period=target_fp, instant_date=target_instant_date
    )
    cl = resolve_instant_metric_from_database(
        canonical, "Current Liabilities", fiscal_year=target_fy, fiscal_period=target_fp, instant_date=target_instant_date
    )
    inv = resolve_instant_metric_from_database(
        canonical, "Inventory", fiscal_year=target_fy, fiscal_period=target_fp, instant_date=target_instant_date
    )
    assets = resolve_instant_metric_from_database(
        canonical, "Total Assets", fiscal_year=target_fy, fiscal_period=target_fp, instant_date=target_instant_date
    )
    equity = resolve_instant_metric_from_database(
        canonical, "Total Equity", fiscal_year=target_fy, fiscal_period=target_fp, instant_date=target_instant_date
    )
    debt = _build_total_debt_resolution(
        canonical, fiscal_year=target_fy, fiscal_period=target_fp, instant_date=target_instant_date
    )

    ratio_results = {
        "gross_profit_margin": calculate_gross_profit_margin(gp, rev),
        "operating_profit_margin": calculate_operating_profit_margin(op_inc, rev),
        "net_profit_margin": calculate_net_profit_margin(ni, rev),
        "current_ratio": calculate_current_ratio(ca, cl),
        "quick_ratio": calculate_quick_ratio(ca, inv, cl),
        "debt_to_equity_ratio": calculate_debt_to_equity_ratio(debt, equity),
        "return_on_assets": calculate_return_on_assets(ni, assets),
        "return_on_equity": calculate_return_on_equity(ni, equity),
    }

    serialized = {k: _serialize_calc(v) for k, v in ratio_results.items()}
    limitations = [
        f"{k}: {err}"
        for k, v in ratio_results.items()
        if not v.is_calculated
        for err in v.errors
    ]

    return {
        "company": canonical,
        "status": (
            "completed"
            if any(v.is_calculated for v in ratio_results.values())
            else "not_found"
        ),
        "period": (
            {
                "fiscal_year": duration_period.get("fiscal_year"),
                "fiscal_period": duration_period.get("fiscal_period"),
                "period_scope": duration_period.get("period_scope"),
                "end_date": duration_period["end_date"].isoformat(),
            }
            if duration_period
            else None
        ),
        "ratios": serialized,
        "limitations": limitations,
    }


def _parse_period_label(period_str: str) -> dict[str, Any]:
    cleaned = period_str.strip()
    q_match = re.fullmatch(
        r"(?:Q([1-4])\s*FY(\d{4})|FY(\d{4})\s*Q([1-4]))",
        cleaned,
        re.IGNORECASE,
    )
    if q_match:
        quarter = q_match.group(1) or q_match.group(4)
        fy = int(q_match.group(2) or q_match.group(3))
        return {"fiscal_year": fy, "fiscal_period": f"Q{quarter}", "type": "quarter"}
    fy_match = re.fullmatch(r"FY(\d{4})", cleaned, re.IGNORECASE)
    if fy_match:
        return {"fiscal_year": int(fy_match.group(1)), "fiscal_period": "FY", "type": "annual"}
    raise ValueError(f"Unsupported reporting period format: {period_str}")


def compare_periods(
    company: str,
    metric: str,
    periods: list[str] | None = None,
    period_scope: str | None = None,
) -> dict[str, Any]:
    """Compare a financial metric across multiple periods (YoY, QoQ, or multi-year trend)."""
    identity = _resolve_company_identity(company)
    if identity["status"] != "resolved":
        return {
            "company": company,
            "metric": metric,
            "status": identity["status"],
            "observations": [],
            "comparisons": [],
            "trend": None,
            "limitations": [identity["reason"]],
        }

    canonical = identity["canonical_name"]
    available = get_available_reporting_periods(canonical, metric)

    resolved_periods: list[dict[str, Any]] = []
    limitations: list[str] = []

    if periods:
        for p_str in periods:
            try:
                parsed = _parse_period_label(p_str)
            except ValueError as exc:
                limitations.append(str(exc))
                continue
            if parsed["type"] == "quarter":
                scope = period_scope or "standalone"
                p = resolve_fiscal_quarter_period(
                    canonical, metric, parsed["fiscal_year"], parsed["fiscal_period"], scope
                )
            else:
                p = resolve_fiscal_year_period(
                    canonical, metric, f"FY{parsed['fiscal_year']}"
                )
            if p is None:
                limitations.append(f"Period {p_str} not found for {metric}.")
            else:
                resolved_periods.append(p)
    else:
        annual = [
            p for p in available
            if p.get("fiscal_period") == "FY" or p.get("period_scope") == "annual"
        ]
        resolved_periods = annual if len(annual) >= 2 else available

    # Sort chronologically by end_date
    unique = {
        (p["start_date"], p["end_date"], p.get("period_scope")): p
        for p in resolved_periods
    }
    ordered_periods = sorted(unique.values(), key=lambda x: x["end_date"])

    observations: list[tuple[dict[str, Any], ResolutionResult]] = []
    for p in ordered_periods:
        res = _resolve_duration_metric(canonical, metric, p)
        if res.is_resolved:
            observations.append((p, res))
        else:
            limitations.append(f"{p.get('period_label')}: {res.reason}")

    serialized_obs = [
        {
            "fiscal_year": p.get("fiscal_year"),
            "fiscal_period": p.get("fiscal_period"),
            "period_scope": p.get("period_scope"),
            "start_date": p["start_date"].isoformat(),
            "end_date": p["end_date"].isoformat(),
            "value": str(res.selected.value),
            "currency": res.selected.currency,
            "unit": res.selected.unit,
        }
        for p, res in observations
        if res.selected is not None
    ]

    comparisons = []
    for idx in range(1, len(observations)):
        prev_p, prev_res = observations[idx - 1]
        curr_p, curr_res = observations[idx]
        growth = calculate_period_growth(metric, curr_res, prev_res)
        comparisons.append(
            {
                "from_period": f"{prev_p.get('fiscal_period') or ''} FY{prev_p.get('fiscal_year')}".strip(),
                "to_period": f"{curr_p.get('fiscal_period') or ''} FY{curr_p.get('fiscal_year')}".strip(),
                "calculation": _serialize_calc(growth),
            }
        )

    trend = None
    if len(observations) >= 2:
        first_val = observations[0][1].selected.value
        last_val = observations[-1][1].selected.value
        overall_change = (
            str(percentage_change(last_val, first_val))
            if first_val != 0
            else None
        )
        cagr_val = None
        if len(observations) >= 2 and first_val > 0 and last_val >= 0:
            try:
                cagr_val = str(cagr(first_val, last_val, len(observations) - 1))
            except ValueError:
                cagr_val = None
        direction = (
            "increasing"
            if last_val > first_val
            else "decreasing"
            if last_val < first_val
            else "flat"
        )
        trend = {
            "periods_analyzed": len(observations),
            "direction": direction,
            "overall_percentage_change": overall_change,
            "cagr_percent": cagr_val,
        }

    return {
        "company": canonical,
        "metric": metric,
        "status": "completed" if serialized_obs else "not_found",
        "observations": serialized_obs,
        "comparisons": comparisons,
        "trend": trend,
        "limitations": limitations,
    }


def compare_companies(
    companies: list[str],
    metrics: list[str],
    fiscal_year: int | None = None,
    fiscal_period: str | None = None,
    period_scope: str | None = None,
) -> dict[str, Any]:
    """Compare financial metrics across multiple companies with currency/unit validation."""
    if len(companies) < 2:
        raise ValueError("At least two companies are required for comparison.")
    if not metrics:
        raise ValueError("At least one metric is required for comparison.")

    company_entries: list[dict[str, Any]] = []
    limitations: list[str] = []

    for comp in companies:
        identity = _resolve_company_identity(comp)
        if identity["status"] != "resolved":
            limitations.append(f"{comp}: {identity['reason']}")
            company_entries.append({"requested": comp, "canonical": None, "status": identity["status"]})
        else:
            company_entries.append(
                {
                    "requested": comp,
                    "canonical": identity["canonical_name"],
                    "status": "resolved",
                }
            )

    metric_comparisons: dict[str, Any] = {}
    for metric in metrics:
        rows = []
        currencies = set()
        units = set()
        for entry in company_entries:
            canonical = entry["canonical"]
            if not canonical:
                continue
            period = _resolve_duration_period(
                canonical, metric, fiscal_year=fiscal_year, fiscal_period=fiscal_period, period_scope=period_scope
            )
            if period is not None:
                res = _resolve_duration_metric(canonical, metric, period)
            else:
                res = resolve_instant_metric_from_database(
                    canonical, metric, fiscal_year=fiscal_year, fiscal_period=fiscal_period
                )
            if res.is_resolved and res.selected is not None:
                m = res.selected
                currencies.add(m.currency)
                units.add(m.unit)
                rows.append(
                    {
                        "company": canonical,
                        "value": str(m.value),
                        "currency": m.currency,
                        "unit": m.unit,
                        "fiscal_year": m.period.fiscal_year,
                        "fiscal_period": m.period.fiscal_period,
                    }
                )
            else:
                limitations.append(f"{canonical} - {metric}: {res.reason}")

        compatible = len(currencies) <= 1 and len(units) <= 1
        ranking = None
        if compatible and len(rows) >= 2:
            sorted_rows = sorted(rows, key=lambda r: Decimal(r["value"]), reverse=True)
            ranking = [r["company"] for r in sorted_rows]
        elif not compatible:
            limitations.append(
                f"{metric}: Cannot rank companies with incompatible currencies/units ({currencies}, {units})."
            )

        metric_comparisons[metric] = {
            "compatible": compatible,
            "values": rows,
            "ranking_highest_to_lowest": ranking,
        }

    return {
        "companies": company_entries,
        "metrics": metric_comparisons,
        "status": "completed" if any(v["values"] for v in metric_comparisons.values()) else "not_found",
        "limitations": limitations,
    }


def analyze_segments(
    company: str,
    metric: str = "Revenue",
    fiscal_year: int | None = None,
    fiscal_period: str = "FY",
    period_scope: str | None = None,
) -> dict[str, Any]:
    """Analyze product/service, operating segment, and geographic revenue breakdowns."""
    identity = _resolve_company_identity(company)
    if identity["status"] != "resolved":
        return {
            "company": company,
            "status": identity["status"],
            "segments": {},
            "limitations": [identity["reason"]],
        }

    canonical = identity["canonical_name"]
    records = get_financial_metrics(company_id=identity["company_id"], metric=metric)

    dimensional = [
        r for r in records
        if r.get("dimensions")
        and r.get("period_type") == "duration"
    ]
    if not dimensional:
        return {
            "company": canonical,
            "metric": metric,
            "status": "not_found",
            "segments": {},
            "limitations": [f"No dimensional segment records found for {metric}."],
        }

    target_fy = fiscal_year
    if target_fy is None:
        years = [r.get("fiscal_year") for r in dimensional if r.get("fiscal_year") is not None]
        if years:
            target_fy = max(years)

    filtered = [
        r for r in dimensional
        if (target_fy is None or r.get("fiscal_year") == target_fy)
        and (fiscal_period is None or r.get("fiscal_period") == fiscal_period)
        and (period_scope is None or r.get("period_scope") == period_scope)
    ]

    grouped: dict[str, list[dict[str, Any]]] = {
        "product_and_service": [],
        "operating_segment": [],
        "geography": [],
        "other": [],
    }
    seen = set()

    for r in filtered:
        dims = r.get("dimensions") or {}
        dim_key = tuple(sorted(dims.items()))
        dedup_key = (dim_key, r.get("fiscal_year"), r.get("fiscal_period"), r.get("period_scope"))
        if dedup_key in seen:
            continue
        seen.add(dedup_key)

        if "srt:ProductOrServiceAxis" in dims:
            bucket = "product_and_service"
            raw_member = dims["srt:ProductOrServiceAxis"]
        elif "us-gaap:StatementBusinessSegmentsAxis" in dims:
            bucket = "operating_segment"
            raw_member = dims["us-gaap:StatementBusinessSegmentsAxis"]
        elif "srt:StatementGeographicalAxis" in dims:
            bucket = "geography"
            raw_member = dims["srt:StatementGeographicalAxis"]
        else:
            bucket = "other"
            raw_member = str(dims)

        member_label = raw_member.split(":")[-1].removesuffix("Member")
        grouped[bucket].append(
            {
                "segment": member_label,
                "dimensions": dims,
                "value": str(r.get("value")),
                "currency": r.get("currency"),
                "unit": r.get("unit"),
                "fiscal_year": r.get("fiscal_year"),
                "fiscal_period": r.get("fiscal_period"),
                "period_scope": r.get("period_scope"),
            }
        )

    return {
        "company": canonical,
        "metric": metric,
        "fiscal_year": target_fy,
        "fiscal_period": fiscal_period,
        "status": "completed" if any(grouped.values()) else "not_found",
        "segments": grouped,
        "limitations": (
            []
            if any(grouped.values())
            else ["No segment breakdown matched the requested period."]
        ),
    }


def get_company_financial_overview(
    company: str,
    fiscal_year: int | None = None,
) -> dict[str, Any]:
    """Build a complete company financial overview across all statements, ratios, and segments."""
    income = analyze_income_statement(company, fiscal_year=fiscal_year)
    balance = analyze_balance_sheet(company, fiscal_year=fiscal_year)
    cash_flow = analyze_cash_flow(company, fiscal_year=fiscal_year)
    ratios = analyze_financial_ratios(company, fiscal_year=fiscal_year)
    segments = analyze_segments(company, fiscal_year=fiscal_year)

    statuses = {
        income["status"],
        balance["status"],
        cash_flow["status"],
        ratios["status"],
    }
    overall_status = "completed" if "completed" in statuses else "not_found"

    return {
        "company": income.get("company") or company,
        "fiscal_year": fiscal_year,
        "status": overall_status,
        "income_statement": income,
        "balance_sheet": balance,
        "cash_flow": cash_flow,
        "ratios": ratios,
        "segments": segments,
    }
