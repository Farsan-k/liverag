
import unittest
from decimal import Decimal

from financial_extraction.models import FinancialRecord
from financial_extraction.validators.balance_sheet import validate_balance_sheet


def record(metric, value_2025, value_2024):
    return FinancialRecord(
        company="Microsoft",
        metric=metric,
        values={
            "2025": Decimal(str(value_2025)),
            "2024": Decimal(str(value_2024)),
        },
        source_label=metric,
        page_number=50,
    )


class TestMicrosoftBalanceSheetValidator(unittest.TestCase):

    def setUp(self):
        self.records = [
            # Current assets
            record("Cash and cash equivalents", 30000, 20000),
            record("Short-term investments", 60000, 50000),
            record(
                "Accounts receivable, net of allowance for doubtful accounts of $944 and $830",
                56000, 53000,
            ),
            record("Inventories", 1200, 1500),
            record("Other current assets", 25000, 20000),
            record("Total current assets", 172200, 144500),

            # Non-current assets
            record(
                "Property and equipment, net of accumulated depreciation of $93,653 and $76,421",
                150000, 120000,
            ),
            record("Operating lease right-of-use assets", 20000, 18000),
            record("Equity and other investments", 10000, 8000),
            record("Goodwill", 119000, 100000),
            record("Intangible assets, net", 20, 30),
            record("Other long-term assets", 10000, 9000),
            record("Total assets", 481220, 399530),

            # Current liabilities
            record("Accounts payable", 20000, 18000),
            record("Short-term debt", 10000, 8000),
            record("Current portion of long-term debt", 5000, 4000),
            record("Accrued compensation", 12000, 11000),
            record("Short-term income taxes", 5000, 4000),
            record("Short-term unearned revenue", 50000, 45000),
            record("Other current liabilities", 30000, 25000),
            record("Total current liabilities", 132000, 115000),

            # Non-current liabilities
            record("Long-term debt", 40000, 35000),
            record("Long-term income taxes", 20000, 18000),
            record("Long-term unearned revenue", 30000, 28000),
            record("Deferred income taxes", 10000, 9000),
            record("Operating lease liabilities", 15000, 13000),
            record("Other long-term liabilities", 20000, 18000),
            record("Total liabilities", 267000, 236000),

            # Shareholders' equity
            record("Common stock and paid-in capital", 110000, 90000),
            record("Retained earnings", 110000, 80000),
            record("Accumulated other comprehensive loss", -5780, -6470),
            record("Total shareholders' equity", 214220, 163530),
        ]

    def test_no_missing_or_failed_checks(self):
        report = validate_balance_sheet(
            self.records,
            years=("2025", "2024"),
            profile="microsoft",
        )

        missing_checks = [
            check for check in report.checks
            if check.status == "MISSING"
        ]

        failed_checks = [
            check for check in report.checks
            if check.status == "FAIL"
        ]

        self.assertEqual(missing_checks, [])
        self.assertEqual(failed_checks, [])

    def test_accounting_equation_passes_for_both_years(self):
        report = validate_balance_sheet(
            self.records,
            years=("2025", "2024"),
            profile="microsoft",
        )

        accounting_checks = [
            check for check in report.checks
            if check.name == "Assets = Liabilities + Equity"
        ]

        self.assertEqual(len(accounting_checks), 2)

        for check in accounting_checks:
            self.assertEqual(check.status, "PASS")

    def test_component_totals_pass(self):
        report = validate_balance_sheet(
            self.records,
            years=("2025", "2024"),
            profile="microsoft",
        )

        component_checks = [
            check for check in report.checks
            if check.name != "Assets = Liabilities + Equity"
        ]

        for check in component_checks:
            self.assertEqual(
                check.status,
                "PASS",
                msg=f"{check.name} failed for {check.year}",
            )


if __name__ == "__main__":
    unittest.main()
