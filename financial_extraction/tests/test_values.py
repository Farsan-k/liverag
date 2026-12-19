
import unittest
from decimal import Decimal

from financial_extraction.parsers.values import (
    parse_financial_value,
    combine_amount,
)


class TestFinancialValues(unittest.TestCase):

    def test_positive_with_commas(self):
        self.assertEqual(
            parse_financial_value("35,934"),
            Decimal("35934"),
        )

    def test_parentheses_negative(self):
        self.assertEqual(
            parse_financial_value("(14,264)"),
            Decimal("-14264"),
        )

    def test_minus_negative(self):
        self.assertEqual(
            parse_financial_value("-5,571"),
            Decimal("-5571"),
        )

    def test_currency_symbol(self):
        self.assertEqual(
            parse_financial_value("$35,934"),
            Decimal("35934"),
        )

    def test_combined_tokens(self):
        self.assertEqual(
            combine_amount(["$", "35,934"]),
            Decimal("35934"),
        )

    def test_non_number(self):
        self.assertIsNone(parse_financial_value("N/A"))

    def test_decimal_precision(self):
        self.assertEqual(
            parse_financial_value("123456789.123456789"),
            Decimal("123456789.123456789"),
        )

    def test_decimal_with_commas(self):
        self.assertEqual(
            parse_financial_value("1,234,567.89"),
            Decimal("1234567.89"),
        )

    def test_zero(self):
        self.assertEqual(
            parse_financial_value("0"),
            Decimal("0"),
        )

    def test_invalid_comma_grouping(self):
        self.assertIsNone(parse_financial_value("35,93,4"))

    def test_empty_value(self):
        self.assertIsNone(parse_financial_value(""))

    def test_none_value(self):
        self.assertIsNone(parse_financial_value(None))

    def test_invalid_multiple_signs(self):
        self.assertIsNone(parse_financial_value("--123"))

    def test_combined_decimal_tokens(self):
        self.assertEqual(
            combine_amount(["$", "1,234", ".", "56"]),
            Decimal("1234.56"),
        )


if __name__ == "__main__":
    unittest.main()
