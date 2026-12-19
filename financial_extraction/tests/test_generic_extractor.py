
import unittest
from decimal import Decimal
from pathlib import Path

from financial_extraction.extractors.generic import (
    GenericFinancialPDFExtractor,
)
from financial_extraction.parsers.pdf_tables import PDFTableRow


class TestGenericFinancialExtractor(unittest.TestCase):

    def setUp(self):
        self.extractor = GenericFinancialPDFExtractor(
            pdf_path="sample.pdf",
            company="Test Technologies",
        )

    def make_row(self, cells, index):
        return PDFTableRow(
            cells=cells,
            page_number=1,
            row_index=index,
        )

    def test_parse_millions(self):
        result = self.extractor._parse_amount("$12.4 million")

        self.assertEqual(
            result,
            (Decimal("12.4"), "USD", "millions"),
        )

    def test_parse_thousands(self):
        result = self.extractor._parse_amount("$500 thousand")

        self.assertEqual(
            result,
            (Decimal("500"), "USD", "thousands"),
        )

    def test_parse_billions(self):
        result = self.extractor._parse_amount("$2.5 billion")

        self.assertEqual(
            result,
            (Decimal("2.5"), "USD", "billions"),
        )

    def test_parse_negative_amount(self):
        result = self.extractor._parse_amount("($1,234.56)")

        self.assertEqual(
            result,
            (Decimal("-1234.56"), "USD", "units"),
        )

    def test_parse_euro_currency(self):
        result = self.extractor._parse_amount("€25.5 million")

        self.assertEqual(
            result,
            (Decimal("25.5"), "EUR", "millions"),
        )

    def test_invalid_amount_returns_none(self):
        self.assertIsNone(
            self.extractor._parse_amount("Not available")
        )

    def test_extract_revenue_and_net_income(self):
        rows = [
            self.make_row(
                ["Metric", "FY 2025", "FY 2024"], 0
            ),
            self.make_row(
                ["Revenue", "$12.4 million", "$10.8 million"], 1
            ),
            self.make_row(
                ["Net income", "$1.7 million", "$1.2 million"], 2
            ),
        ]

        records, years = self.extractor._extract_table(
            rows,
            page_number=1,
        )

        self.assertEqual(years, ["2025", "2024"])
        self.assertEqual(len(records), 2)

        revenue = next(
            record for record in records
            if record.metric == "Revenue"
        )

        self.assertEqual(
            revenue.values,
            {
                "2025": Decimal("12.4"),
                "2024": Decimal("10.8"),
            },
        )

    def test_unknown_metric_is_ignored(self):
        rows = [
            self.make_row(
                ["Metric", "FY 2025", "FY 2024"], 0
            ),
            self.make_row(
                ["Customer satisfaction", "95", "90"], 1
            ),
        ]

        records, years = self.extractor._extract_table(
            rows,
            page_number=1,
        )

        self.assertEqual(records, [])

    def test_missing_reporting_years(self):
        rows = [
            self.make_row(
                ["Metric", "Current", "Previous"], 0
            ),
            self.make_row(
                ["Revenue", "$12.4 million", "$10.8 million"], 1
            ),
        ]

        records, years = self.extractor._extract_table(
            rows,
            page_number=1,
        )

        self.assertEqual(records, [])
        self.assertEqual(years, [])

    def test_page_number_is_preserved(self):
        rows = [
            self.make_row(
                ["Metric", "FY 2025", "FY 2024"], 0
            ),
            self.make_row(
                ["Revenue", "$12.4 million", "$10.8 million"], 1
            ),
        ]

        records, _ = self.extractor._extract_table(
            rows,
            page_number=4,
        )

        self.assertEqual(records[0].page_number, 4)

    def test_table_level_millions_context(self):
        rows = [
            self.make_row(
                ["Metric", "FY 2025", "FY 2024"], 0
            ),
            self.make_row(
                ["Revenue", "12.4", "10.8"], 1
            ),
            self.make_row(
                ["Net income", "1.7", "1.2"], 2
            ),
        ]

        records, years = self.extractor._extract_table(
            rows,
            page_number=1,
            context_text="Amounts in USD millions",
        )

        self.assertEqual(years, ["2025", "2024"])
        self.assertEqual(len(records), 2)

        revenue = next(
            record for record in records
            if record.metric == "Revenue"
        )

        self.assertEqual(revenue.currency, "USD")
        self.assertEqual(revenue.unit, "millions")
        self.assertEqual(
            revenue.values["2025"],
            Decimal("12.4"),
        )

    def test_table_level_thousands_context(self):
        rows = [
            self.make_row(
                ["Metric", "FY 2025", "FY 2024"], 0
            ),
            self.make_row(
                ["Revenue", "500", "400"], 1
            ),
        ]

        records, years = self.extractor._extract_table(
            rows,
            page_number=1,
            context_text="USD in thousands",
        )

        self.assertEqual(len(records), 1)
        self.assertEqual(records[0].currency, "USD")
        self.assertEqual(records[0].unit, "thousands")
        self.assertEqual(
            records[0].values["2025"],
            Decimal("500"),
        )


if __name__ == "__main__":
    unittest.main()
