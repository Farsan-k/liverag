from decimal import Decimal

from app.analysis.schemas import (
    FinancialMetric,
    ReportingPeriod,
    SourceProvenance,
)
from app.analysis.statement_validation import validate_financial_statement


def make_metric(name, value, year=2025, unit="USD millions", currency="USD"):
    return FinancialMetric(
        company=None,
        metric=name,
        value=Decimal(str(value)),
        unit=unit,
        currency=currency,
        period=ReportingPeriod(
            label=f"FY{year}",
            period_type="unknown",
            fiscal_year=year,
            fiscal_period="FY",
            period_scope="unknown",
        ),
        source=SourceProvenance(
            source_type="pdf",
            fact_id=f"{name}_{year}",
        ),
    )


def test_valid_income_statement_formulas():
    metrics = [
        make_metric("Revenue", "12.4"),
        make_metric("Cost of Revenue", "5.3"),
        make_metric("Gross Profit", "7.1"),
        make_metric("Operating Expenses", "4.9"),
        make_metric("Operating Income", "2.2"),
    ]

    report = validate_financial_statement(metrics)

    assert report.passed == 2
    assert report.failed == 0


def test_invalid_gross_profit_formula():
    metrics = [
        make_metric("Revenue", "12.4"),
        make_metric("Cost of Revenue", "5.3"),
        make_metric("Gross Profit", "8.0"),
    ]

    report = validate_financial_statement(metrics)

    assert report.failed == 1


def test_valid_balance_sheet_formula():
    metrics = [
        make_metric("Total Assets", "18.5"),
        make_metric("Total Liabilities", "7.2"),
        make_metric("Total Equity", "11.3"),
    ]

    report = validate_financial_statement(metrics)

    assert report.passed == 1


def test_missing_equity_skips_balance_sheet_check():
    metrics = [
        make_metric("Total Assets", "18.5"),
        make_metric("Total Liabilities", "7.2"),
    ]

    report = validate_financial_statement(metrics)

    assert report.passed == 0
    assert len(report.skipped_checks) == 3


def test_incompatible_units_skip_validation():
    metrics = [
        make_metric("Revenue", "12.4"),
        make_metric("Cost of Revenue", "5.3", unit="USD"),
        make_metric("Gross Profit", "7.1"),
    ]

    report = validate_financial_statement(metrics)

    assert report.passed == 0
    assert report.failed == 0


def test_multiple_fiscal_years_are_validated_separately():
    metrics = [
        make_metric("Revenue", "12.4", 2025),
        make_metric("Cost of Revenue", "5.3", 2025),
        make_metric("Gross Profit", "7.1", 2025),
        make_metric("Revenue", "10.8", 2024),
        make_metric("Cost of Revenue", "4.8", 2024),
        make_metric("Gross Profit", "6.0", 2024),
    ]

    report = validate_financial_statement(metrics)

    assert report.passed == 2
    assert report.failed == 0




def test_duplicate_metric_is_reported_as_skipped():
    metrics = [
        make_metric("Revenue", "12.4"),
        make_metric("Revenue", "12.4"),
        make_metric("Cost of Revenue", "5.3"),
        make_metric("Gross Profit", "7.1"),
    ]

    report = validate_financial_statement(metrics)

    assert report.passed == 0
    assert any("duplicate component: Revenue" in item
               for item in report.skipped_checks)


def test_company_mismatch_is_reported_as_skipped():
    metrics = [
        make_metric("Revenue", "12.4"),
        make_metric("Cost of Revenue", "5.3"),
        make_metric("Gross Profit", "7.1"),
    ]

    metrics[1] = metrics[1].model_copy(
        update={"company": "Another Company"}
    )

    report = validate_financial_statement(metrics)

    assert report.passed == 0
    assert any("company mismatch" in item
               for item in report.skipped_checks)


def test_different_reporting_periods_are_not_mixed():
    metrics = [
        make_metric("Revenue", "12.4"),
        make_metric("Cost of Revenue", "5.3"),
        make_metric("Gross Profit", "7.1"),
    ]

    metrics[1] = metrics[1].model_copy(
        update={
            "period": ReportingPeriod(
                label="Q1 FY2025",
                period_type="unknown",
                fiscal_year=2025,
                fiscal_period="Q1",
                period_scope="unknown",
            )
        }
    )

    report = validate_financial_statement(metrics)

    assert report.passed == 0
    assert any("Q1" in item for item in report.skipped_checks)



def test_equivalent_units_are_compatible():
    metrics = [
        make_metric("Revenue", "12.4", unit="millions"),
        make_metric("Cost of Revenue", "5300", unit="thousands"),
        make_metric("Gross Profit", "7.1", unit="millions"),
    ]

    report = validate_financial_statement(metrics)

    assert report.passed == 1
    assert report.failed == 0
    assert report.checks[0].calculated == Decimal("7.1")


def test_billions_and_millions_are_compatible():
    metrics = [
        make_metric("Revenue", "1.2", unit="billions"),
        make_metric("Cost of Revenue", "200", unit="millions"),
        make_metric("Gross Profit", "1000", unit="millions"),
    ]

    report = validate_financial_statement(metrics)

    assert report.passed == 1
    assert report.failed == 0
    assert report.checks[0].calculated == Decimal("1000")


def test_unknown_units_skip_validation():
    metrics = [
        make_metric("Revenue", "12.4", unit="custom_unit"),
        make_metric("Cost of Revenue", "5.3", unit="custom_unit"),
        make_metric("Gross Profit", "7.1", unit="custom_unit"),
    ]

    report = validate_financial_statement(metrics)

    assert report.passed == 0
    assert report.failed == 0
    assert any("unit" in item for item in report.skipped_checks)
