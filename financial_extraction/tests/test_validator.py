
import unittest
from decimal import Decimal

from financial_extraction.models import FinancialRecord
from financial_extraction.validators.balance_sheet import validate_balance_sheet


def record(metric, value_2025, value_2024):
    return FinancialRecord(
        company="Apple",
        metric=metric,
        values={
            "2025": Decimal(str(value_2025)),
            "2024": Decimal(str(value_2024)),
        },
        source_label=metric,
        page_number=33,
    )


class TestBalanceSheetValidator(unittest.TestCase):

    def test_accounting_equation_passes(self):
        records = [
            record("Total assets", 100, 90),
            record("Total liabilities", 60, 50),
            record("Total shareholders' equity", 40, 40),
        ]

        report = validate_balance_sheet(
            records,
            years=("2025", "2024"),
            profile="apple",
        )

        accounting_checks = [
            check
            for check in report.checks
            if check.name == "Assets = Liabilities + Equity"
        ]

        self.assertEqual(len(accounting_checks), 2)

        for check in accounting_checks:
            self.assertEqual(check.status, "PASS")

    def test_missing_metric_is_detected(self):
        records = [
            record("Total assets", 100, 90),
            record("Total liabilities", 60, 50),
        ]

        report = validate_balance_sheet(
            records,
            years=("2025", "2024"),
            profile="apple",
        )

        missing_checks = [
            check
            for check in report.checks
            if check.status == "MISSING"
        ]

        self.assertTrue(len(missing_checks) > 0)


if __name__ == "__main__":
    unittest.main()
