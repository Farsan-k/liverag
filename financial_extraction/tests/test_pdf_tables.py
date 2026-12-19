
import unittest

import pymupdf

from financial_extraction.parsers.pdf_tables import (
    _extract_cell_text,
    extract_pdf_tables,
)


class TestPDFTableExtraction(unittest.TestCase):

    def setUp(self):
        self.doc = pymupdf.open()
        self.page = self.doc.new_page()

    def tearDown(self):
        self.doc.close()

    def test_decimal_value_preserved(self):
        self.page.insert_text((50, 50), "$12.4 million")

        text = _extract_cell_text(
            self.page,
            (40, 35, 180, 60),
        )

        self.assertEqual(text, "$12.4 million")

    def test_multiple_words_preserved(self):
        self.page.insert_text((50, 50), "Cash and cash equivalents")

        text = _extract_cell_text(
            self.page,
            (40, 35, 250, 60),
        )

        self.assertEqual(text, "Cash and cash equivalents")

    def test_empty_cell(self):
        text = _extract_cell_text(
            self.page,
            (40, 35, 180, 60),
        )

        self.assertEqual(text, "")

    def test_none_cell(self):
        text = _extract_cell_text(self.page, None)

        self.assertEqual(text, "")

    def test_negative_value_preserved(self):
        self.page.insert_text((50, 50), "($1,234.56)")

        text = _extract_cell_text(
            self.page,
            (40, 35, 180, 60),
        )

        self.assertEqual(text, "($1,234.56)")

    def test_extract_complete_table(self):
        x_positions = [50, 200, 300, 400]
        y_positions = [70, 100, 130, 160]

        for x in x_positions:
            self.page.draw_line(
                (x, 70),
                (x, 160),
            )

        for y in y_positions:
            self.page.draw_line(
                (50, y),
                (400, y),
            )

        rows = [
            ["Metric", "FY 2025", "FY 2024"],
            ["Revenue", "$12.4 million", "$10.8 million"],
            ["Net income", "$1.7 million", "$1.2 million"],
        ]

        for row_index, row in enumerate(rows):
            y = 90 + row_index * 30

            for col_index, value in enumerate(row):
                self.page.insert_text(
                    (55 + col_index * 100, y),
                    value,
                    fontsize=8,
                )

        tables = extract_pdf_tables(
            self.page,
            page_number=3,
        )

        self.assertEqual(len(tables), 1)
        self.assertEqual(len(tables[0]), 3)

        self.assertEqual(
            tables[0][1].cells,
            ["Revenue", "$12.4 million", "$10.8 million"],
        )

        self.assertEqual(
            tables[0][2].cells,
            ["Net income", "$1.7 million", "$1.2 million"],
        )

        self.assertEqual(tables[0][0].page_number, 3)

    def test_empty_page_returns_no_tables(self):
        tables = extract_pdf_tables(self.page)

        self.assertEqual(tables, [])


if __name__ == "__main__":
    unittest.main()
