
import re
from pathlib import Path
from decimal import Decimal

import pymupdf

from ..models import FinancialRecord, ExtractionResult
from ..parsers.pdf_tables import extract_pdf_tables
from ..parsers.values import parse_financial_value
from ..normalization import normalize_label


METRIC_ALIASES = {
    # Income statement
    "revenue": "Revenue",
    "total revenue": "Revenue",
    "net sales": "Revenue",
    "sales revenue": "Revenue",
    "cost of revenue": "Cost of revenue",
    "cost of sales": "Cost of revenue",
    "cost of goods sold": "Cost of goods sold",
    "gross profit": "Gross profit",
    "operating expenses": "Operating expenses",
    "research and development": "Research and development",
    "selling general and administrative": "Selling, general and administrative",
    "selling, general and administrative": "Selling, general and administrative",
    "operating income": "Operating income",
    "income from operations": "Operating income",
    "interest expense": "Interest expense",
    "income before taxes": "Income before taxes",
    "income tax expense": "Income tax expense",
    "net income": "Net income",
    "net earnings": "Net income",

    # Balance sheet
    "cash": "Cash and cash equivalents",
    "cash and cash equivalents": "Cash and cash equivalents",
    "accounts receivable": "Accounts receivable",
    "accounts receivable net": "Accounts receivable, net",
    "inventories": "Inventories",
    "inventory": "Inventories",
    "total current assets": "Total current assets",
    "total assets": "Total assets",
    "accounts payable": "Accounts payable",
    "total current liabilities": "Total current liabilities",
    "total liabilities": "Total liabilities",
    "total stockholders equity": "Total shareholders' equity",
    "total stockholders' equity": "Total shareholders' equity",
    "total shareholders equity": "Total shareholders' equity",
    "total shareholders' equity": "Total shareholders' equity",
}


YEAR_PATTERN = re.compile(
    r"\b(?:FY\s*)?(20\d{2})\b",
    re.IGNORECASE,
)

AMOUNT_PATTERN = re.compile(
    r"^\s*(.*?)\s*"
    r"(\(?-?\s*\$?\s*\d[\d,]*(?:\.\d+)?\s*\)?)"
    r"\s*(.*?)\s*$"
)


UNIT_ALIASES = {
    "thousand": "thousands",
    "thousands": "thousands",
    "million": "millions",
    "millions": "millions",
    "billion": "billions",
    "billions": "billions",
}


class GenericFinancialPDFExtractor:
    """
    Generic table-based financial PDF extractor.

    Scans PDF pages for tables, identifies recognized financial
    metrics and extracts values associated with reporting years.
    """

    company = "Unknown"
    extraction_method = "pymupdf_generic_tables"

    def __init__(self, pdf_path, company=None, page_number=None, years=None):
        self.pdf_path = Path(pdf_path)
        self.company = (company or "Unknown").strip()
        self.page_number = page_number
        self.requested_years = (
            tuple(str(year) for year in years)
            if years else None
        )

    @staticmethod
    def _detect_years(header_cells):
        years = []

        for cell in header_cells:
            matches = YEAR_PATTERN.findall(cell or "")

            for year in matches:
                if year not in years:
                    years.append(year)

        return years

    @staticmethod
    def _detect_currency(text):
        upper = text.upper()

        if "€" in text or "EUR" in upper or "â‚¬" in text:
            return "EUR"

        if "£" in text or "GBP" in upper or "Â£" in text:
            return "GBP"

        if "₹" in text or "INR" in upper or "â‚¹" in text:
            return "INR"

        if "$" in text or "USD" in upper:
            return "USD"

        return "UNKNOWN"

    @staticmethod
    def _detect_table_context(context_text):
        """
        Detect currency and scale declared outside table cells.

        Examples:
            Amounts in USD millions
            USD in thousands
            Figures in EUR billions
        """
        if not context_text:
            return "UNKNOWN", None

        currency = GenericFinancialPDFExtractor._detect_currency(
            context_text
        )

        normalized_context = normalize_label(context_text)

        unit = None

        for alias, canonical in UNIT_ALIASES.items():
            if re.search(
                rf"\b{re.escape(alias)}\b",
                normalized_context,
            ):
                unit = canonical
                break

        return currency, unit

    @staticmethod
    def _parse_amount(text):
        """
        Return (numeric value, currency, unit).

        Values remain expressed in their reported scale.
        For example, 12.4 million becomes Decimal('12.4'),
        with unit='millions'.
        """
        if not text:
            return None

        match = AMOUNT_PATTERN.match(text)

        if not match:
            return None

        prefix, number_text, suffix = match.groups()

        currency = GenericFinancialPDFExtractor._detect_currency(
            prefix + number_text
        )

        normalized_suffix = normalize_label(suffix)
        unit = UNIT_ALIASES.get(normalized_suffix, "units")

        value = parse_financial_value(number_text)

        if value is None:
            return None

        return value, currency, unit

    def _extract_table(
        self,
        rows,
        page_number,
        context_text="",
    ):
        if len(rows) < 2:
            return [], []

        context_currency, context_unit = (
            self._detect_table_context(context_text)
        )

        header = rows[0].cells
        years = self._detect_years(header)

        if self.requested_years:
            years = list(self.requested_years)

        if len(years) < 2:
            return [], []

        year_columns = {}

        for index, cell in enumerate(header):
            matches = YEAR_PATTERN.findall(cell or "")

            if matches:
                year_columns[matches[0]] = index

        if not year_columns:
            return [], []

        records = []

        for row in rows[1:]:
            cells = row.cells

            if not cells:
                continue

            source_label = (cells[0] or "").strip()
            normalized_label = normalize_label(source_label)

            metric = METRIC_ALIASES.get(normalized_label)

            if not metric:
                continue

            values = {}
            currencies = set()
            units = set()

            for year in years:
                column = year_columns.get(year)

                if column is None or column >= len(cells):
                    continue

                parsed = self._parse_amount(cells[column])

                if parsed is None:
                    continue

                value, currency, unit = parsed

                # Apply table context only when the cell
                # does not provide its own currency or scale.
                if currency == "UNKNOWN":
                    currency = context_currency

                if unit == "units" and context_unit:
                    unit = context_unit

                values[year] = value
                currencies.add(currency)
                units.add(unit)

            if not values:
                continue

            if len(currencies) > 1 or len(units) > 1:
                continue

            records.append(
                FinancialRecord(
                    company=self.company,
                    metric=metric,
                    values=values,
                    source_label=source_label,
                    page_number=page_number,
                    currency=next(iter(currencies), "UNKNOWN"),
                    unit=next(iter(units), "units"),
                    source_file=self.pdf_path.name,
                    extraction_method=self.extraction_method,
                    metadata={
                        "statement_type": (
                            "income_statement"
                            if metric in {
                                "Revenue",
                                "Cost of revenue",
                                "Cost of goods sold",
                                "Gross profit",
                                "Operating expenses",
                                "Research and development",
                                "Selling, general and administrative",
                                "Operating income",
                                "Interest expense",
                                "Income before taxes",
                                "Income tax expense",
                                "Net income",
                            }
                            else "balance_sheet"
                        ),
                        "extraction_method": self.extraction_method,
                        "unit_context": context_text,
                    },
                )
            )

        return records, years

    @staticmethod
    def _get_table_context(page, rows):
        """
        Retrieve text above the table to identify declared units.

        Uses the first table row's bounding box to avoid applying
        unrelated context from other tables on the same page.
        """
        if not rows or rows[0].bbox is None:
            return ""

        table_top = rows[0].bbox[1]

        if table_top <= 0:
            return ""

        context_rect = pymupdf.Rect(
            0,
            0,
            page.rect.width,
            table_top,
        )

        return page.get_text(
            "text",
            clip=context_rect,
        )

    def extract(self):
        if not self.pdf_path.exists():
            raise FileNotFoundError(
                f"PDF not found: {self.pdf_path}"
            )

        all_records = []
        detected_years = []
        pages_processed = []

        with pymupdf.open(self.pdf_path) as document:
            if not len(document):
                raise ValueError("PDF contains no pages.")

            page_indexes = (
                [self.page_number]
                if self.page_number is not None
                else range(len(document))
            )

            for page_index in page_indexes:
                if page_index < 0 or page_index >= len(document):
                    raise ValueError(
                        f"Invalid PDF page index: {page_index}"
                    )

                page = document[page_index]

                if not page.get_text().strip():
                    continue

                tables = extract_pdf_tables(
                    page,
                    page_number=page_index + 1,
                )

                for table in tables:
                    context_text = self._get_table_context(
                        page,
                        table,
                    )

                    records, years = self._extract_table(
                        table,
                        page_index + 1,
                        context_text=context_text,
                    )

                    if records:
                        all_records.extend(records)
                        pages_processed.append(page_index + 1)

                    for year in years:
                        if year not in detected_years:
                            detected_years.append(year)

        if not all_records:
            raise ValueError(
                "No supported financial metrics were extracted "
                "from the PDF tables."
            )

        return ExtractionResult(
            company=self.company,
            source_file=self.pdf_path.name,
            page_number=pages_processed[0],
            years=detected_years,
            records=all_records,
            metadata={
                "extraction_method": self.extraction_method,
                "pages_processed": sorted(set(pages_processed)),
                "records_extracted": len(all_records),
            },
        )
