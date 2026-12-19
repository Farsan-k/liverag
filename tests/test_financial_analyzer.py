from datetime import date
from decimal import Decimal
import pytest

from app.analysis.calculation_engine import (
    calculate_current_ratio,
    calculate_debt_to_equity_ratio,
    calculate_free_cash_flow,
    calculate_gross_profit_margin,
    calculate_operating_profit_margin,
    calculate_period_growth,
    calculate_quick_ratio,
    calculate_return_on_assets,
    calculate_return_on_equity,
    calculate_working_capital,
)
from app.analysis.financial_analyzer import (
    analyze_balance_sheet,
    analyze_cash_flow,
    analyze_financial_ratios,
    analyze_income_statement,
    analyze_segments,
    compare_companies,
    compare_periods,
    get_company_financial_overview,
)
from app.analysis.ratios import quick_ratio
from app.analysis.calculations import working_capital, free_cash_flow, cagr
from app.analysis.resolution import ResolutionResult
from app.analysis.schemas import (
    FinancialEvidence,
    FinancialMetric,
    ReportingPeriod,
    SourceProvenance,
)


def _dur(metric: str, value: str, company="Acme", currency="USD", unit="USD", start="2025-01-01", end="2025-12-31"):
    return ResolutionResult(
        status="resolved",
        selected=FinancialMetric(
            company=company,
            metric=metric,
            value=Decimal(value),
            unit=unit,
            currency=currency,
            period=ReportingPeriod(
                label=f"{start} to {end}",
                period_type="duration",
                start_date=date.fromisoformat(start),
                end_date=date.fromisoformat(end),
                fiscal_year=int(end[:4]),
                fiscal_period="FY",
                period_scope="annual",
            ),
            source=SourceProvenance(source_type="sec_xbrl", source_document_id=1),
            evidence=FinancialEvidence(text=f"{metric}: {value}"),
        ),
        candidates=(),
        duplicate_sources=(),
        rejected_count=0,
        reason="ok",
    )


def _inst(metric: str, value: str, company="Acme", currency="USD", unit="USD", instant="2025-12-31"):
    return ResolutionResult(
        status="resolved",
        selected=FinancialMetric(
            company=company,
            metric=metric,
            value=Decimal(value),
            unit=unit,
            currency=currency,
            period=ReportingPeriod(
                label=instant,
                period_type="instant",
                instant_date=date.fromisoformat(instant),
                fiscal_year=int(instant[:4]),
                fiscal_period="FY",
                period_scope="unknown",
            ),
            source=SourceProvenance(source_type="sec_xbrl", source_document_id=1),
            evidence=FinancialEvidence(text=f"{metric}: {value}"),
        ),
        candidates=(),
        duplicate_sources=(),
        rejected_count=0,
        reason="ok",
    )


def test_math_helpers_phase4():
    assert working_capital(500, 300) == Decimal("200")
    assert free_cash_flow(1000, 250) == Decimal("750")
    assert quick_ratio(500, 100, 200) == Decimal("2")
    assert cagr(100, 121, 2) == Decimal("10")

    with pytest.raises(ValueError):
        free_cash_flow(1000, -10)
    with pytest.raises(ValueError):
        quick_ratio(500, -5, 200)


def test_calculation_engine_phase4_ratios_and_validation():
    rev = _dur("Revenue", "1000")
    gp = _dur("Gross Profit", "450")
    oi = _dur("Operating Income", "250")
    ni = _dur("Net Income", "150")
    ocf = _dur("Operating Cash Flow", "300")
    capex = _dur("Capital Expenditure", "80")

    ca = _inst("Current Assets", "600")
    inv = _inst("Inventory", "100")
    cl = _inst("Current Liabilities", "300")
    debt = _inst("Total Debt", "200")
    eq = _inst("Total Equity", "500")
    assets = _inst("Total Assets", "1000")

    assert calculate_gross_profit_margin(gp, rev).value == Decimal("45")
    assert calculate_operating_profit_margin(oi, rev).value == Decimal("25")
    assert calculate_current_ratio(ca, cl).value == Decimal("2")
    assert calculate_quick_ratio(ca, inv, cl).value == Decimal("5") / Decimal("3")
    assert calculate_debt_to_equity_ratio(debt, eq).value == Decimal("0.4")
    assert calculate_return_on_assets(ni, assets).value == Decimal("15")
    assert calculate_return_on_equity(ni, eq).value == Decimal("30")
    assert calculate_working_capital(ca, cl).value == Decimal("300")
    assert calculate_free_cash_flow(ocf, capex).value == Decimal("220")

    # Reject incompatible currencies
    eur_cl = _inst("Current Liabilities", "300", currency="EUR")
    blocked = calculate_current_ratio(ca, eur_cl)
    assert blocked.status == "blocked"
    assert "currencies" in blocked.errors[0].lower()

    # Period growth
    prev_ni = _dur("Net Income", "100", start="2024-01-01", end="2024-12-31")
    ni_growth = calculate_period_growth("Net Income", ni, prev_ni)
    assert ni_growth.status == "calculated"
    assert ni_growth.value == Decimal("50")


def test_apple_real_db_income_balance_cashflow_ratios_segments():
    income = analyze_income_statement("Apple Inc.", fiscal_year=2026)
    assert income["status"] == "completed"
    assert "Revenue" in income["metrics"]
    assert "Cost of Revenue" in income["metrics"]
    assert income["calculations"]["gross_profit_margin"]["status"] == "calculated"
    assert income["calculations"]["operating_profit_margin"]["status"] == "calculated"
    assert income["calculations"]["net_profit_margin"]["status"] == "calculated"
    assert income["calculations"]["revenue_growth"]["status"] == "calculated"

    balance = analyze_balance_sheet("Apple Inc.", fiscal_year=2026)
    assert balance["status"] == "completed"
    assert "Total Assets" in balance["metrics"]
    assert "Total Liabilities" in balance["metrics"]
    assert balance["calculations"]["working_capital"]["status"] == "calculated"
    assert balance["calculations"]["debt_to_equity_ratio"]["status"] == "calculated"
    assert balance["accounting_equation"]["balanced"] is True

    cash_flow = analyze_cash_flow("Apple Inc.", fiscal_year=2026)
    assert cash_flow["status"] == "completed"
    assert cash_flow["calculations"]["free_cash_flow"]["status"] == "calculated"
    assert len(cash_flow["trends"]) >= 2

    ratios = analyze_financial_ratios("Apple Inc.", fiscal_year=2026)
    assert ratios["status"] == "completed"
    for key in (
        "gross_profit_margin",
        "operating_profit_margin",
        "net_profit_margin",
        "current_ratio",
        "quick_ratio",
        "debt_to_equity_ratio",
        "return_on_assets",
        "return_on_equity",
    ):
        assert ratios["ratios"][key]["status"] == "calculated", f"{key} failed: {ratios['ratios'][key]}"

    segments = analyze_segments("Apple Inc.", fiscal_year=2026)
    assert segments["status"] == "completed"
    assert segments["segments"]["product_and_service"]
    assert segments["segments"]["geography"]

    comp = compare_periods("Apple Inc.", "Revenue", ["FY2024", "FY2025", "FY2026"])
    assert comp["status"] == "completed"
    assert len(comp["observations"]) == 3
    assert len(comp["comparisons"]) == 2
    assert comp["trend"]["direction"] == "increasing"

    overview = get_company_financial_overview("Apple Inc.", fiscal_year=2026)
    assert overview["status"] == "completed"


def test_compare_companies_handles_missing_and_incompatible(monkeypatch):
    # Mock resolution to verify multi-company comparison compatibility guard
    def fake_resolve(request):
        if request.company == "Alpha":
            return _dur(request.metric, "200", company="Alpha", currency="USD")
        if request.company == "Beta":
            return _dur(request.metric, "100", company="Beta", currency="USD")
        return _dur(request.metric, "100", company="Gamma", currency="EUR")

    monkeypatch.setattr(
        "app.analysis.financial_analyzer._resolve_company_identity",
        lambda c: {"status": "resolved", "company_id": 1, "canonical_name": c, "reason": "ok"},
    )
    monkeypatch.setattr(
        "app.analysis.financial_analyzer._resolve_duration_period",
        lambda *args, **kwargs: {"start_date": date(2025, 1, 1), "end_date": date(2025, 12, 31)},
    )
    monkeypatch.setattr(
        "app.analysis.financial_analyzer._resolve_duration_metric",
        lambda comp, metric, period: fake_resolve(
            type("Req", (), {"company": comp, "metric": metric})()
        ),
    )

    same_curr = compare_companies(["Alpha", "Beta"], ["Revenue"])
    assert same_curr["metrics"]["Revenue"]["compatible"] is True
    assert same_curr["metrics"]["Revenue"]["ranking_highest_to_lowest"] == ["Alpha", "Beta"]

    mixed_curr = compare_companies(["Alpha", "Gamma"], ["Revenue"])
    assert mixed_curr["metrics"]["Revenue"]["compatible"] is False
    assert mixed_curr["metrics"]["Revenue"]["ranking_highest_to_lowest"] is None
