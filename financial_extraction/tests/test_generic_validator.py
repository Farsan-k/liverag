
import unittest
from decimal import Decimal

from financial_extraction.models import FinancialRecord
from financial_extraction.validators.generic import (
    validate_generic_financials,
)


class TestGenericFinancialValidator(unittest.TestCase):

    def make_record(
        self,
        metric,
        values,
        currency="USD",
        unit="millions",
    ):
        return FinancialRecord(
            company="Test Technologies",
            metric=metric,
            values={
                year: Decimal(str(value))
                for year, value in values.items()
            },
            source_label=metric,
            page_number=1,
            currency=currency,
            unit=unit,
        )

    def make_valid_records(self):
        return [
            self.make_record(
                "Revenue",
                {"2025": "12.4", "2024": "10.8"},
            ),
            self.make_record(
                "Cost of revenue",
                {"2025": "5.3", "2024": "4.8"},
            ),
            self.make_record(
                "Gross profit",
                {"2025": "7.1", "2024": "6.0"},
            ),
            self.make_record(
                "Operating expenses",
                {"2025": "4.9", "2024": "4.4"},
            ),
            self.make_record(
                "Operating income",
                {"2025": "2.2", "2024": "1.6"},
            ),
        ]

    def test_valid_financial_calculations(self):
        report = validate_generic_financials(
            self.make_valid_records(),
            ["2025", "2024"],
        )

        self.assertEqual(report.total, 4)
        self.assertEqual(report.passed, 4)
        self.assertEqual(report.failed, 0)

    def test_incorrect_gross_profit_fails(self):
        records = self.make_valid_records()

        records[2] = self.make_record(
            "Gross profit",
            {"2025": "8.0", "2024": "6.0"},
        )

        report = validate_generic_financials(
            records,
            ["2025"],
        )

        gross_profit_check = next(
            check for check in report.checks
            if check.name.startswith("Gross profit")
        )

        self.assertEqual(gross_profit_check.status, "FAIL")

    def test_missing_metrics_are_skipped(self):
        records = [
            self.make_record("Revenue", {"2025": "12.4"}),
        ]

        report = validate_generic_financials(
            records,
            ["2025"],
        )

        self.assertEqual(report.total, 0)

    def test_duplicate_metrics_are_skipped(self):
        records = self.make_valid_records()

        records.append(
            self.make_record("Revenue", {"2025": "12.4"})
        )

        report = validate_generic_financials(
            records,
            ["2025"],
        )

        self.assertEqual(report.total, 1)

    def test_incompatible_currencies_are_skipped(self):
        records = [
            self.make_record("Revenue", {"2025": "12.4"}),
            self.make_record("Cost of revenue", {"2025": "5.3"}),
            self.make_record(
                "Gross profit",
                {"2025": "7.1"},
                currency="EUR",
            ),
        ]

        report = validate_generic_financials(
            records,
            ["2025"],
        )

        self.assertEqual(report.total, 0)

    def test_incompatible_units_are_skipped(self):
        records = [
            self.make_record("Revenue", {"2025": "12.4"}),
            self.make_record("Cost of revenue", {"2025": "5.3"}),
            self.make_record(
                "Gross profit",
                {"2025": "7.1"},
                unit="thousands",
            ),
        ]

        report = validate_generic_financials(
            records,
            ["2025"],
        )

        self.assertEqual(report.total, 0)

    def test_multiple_years_are_validated(self):
        report = validate_generic_financials(
            self.make_valid_records(),
            ["2025", "2024"],
        )

        years = {check.year for check in report.checks}

        self.assertEqual(years, {"2025", "2024"})


if __name__ == "__main__":
    unittest.main()
