from abc import ABC, abstractmethod
from pathlib import Path
import pymupdf

from ..models import FinancialRecord, ExtractionResult


class BaseBalanceSheetExtractor(ABC):
    company = "Unknown"
    years = ("2025", "2024")
    currency = "USD"
    unit = "millions"
    extraction_method = "pymupdf"

    def __init__(self, pdf_path, page_number, years=None):
        self.pdf_path = Path(pdf_path)
        self.page_number = int(page_number)  # zero-based PDF index
        if years:
            self.years = tuple(str(year) for year in years)

    def extract(self) -> ExtractionResult:
        if not self.pdf_path.exists():
            raise FileNotFoundError(f"PDF not found: {self.pdf_path}")

        with pymupdf.open(self.pdf_path) as document:
            if self.page_number < 0 or self.page_number >= len(document):
                raise ValueError(
                    f"PDF page index {self.page_number} is invalid; "
                    f"document has {len(document)} pages."
                )
            page = document[self.page_number]
            text = page.get_text()
            self.validate_page(text)
            records = self.extract_page(page)

        return ExtractionResult(
            company=self.company,
            source_file=self.pdf_path.name,
            page_number=self.page_number + 1,
            years=list(self.years),
            records=records,
            metadata={
                "currency": self.currency,
                "unit": self.unit,
                "extraction_method": self.extraction_method,
            },
        )

    def validate_page(self, page_text: str):
        if not page_text.strip():
            raise ValueError("Selected PDF page contains no selectable text.")

    @abstractmethod
    def extract_page(self, page) -> list[FinancialRecord]:
        raise NotImplementedError

    def make_record(self, metric, values, source_label, y=None, metadata=None):
        return FinancialRecord(
            company=self.company,
            metric=metric,
            values={str(k): v for k, v in values.items() if v is not None},
            source_label=source_label,
            page_number=self.page_number + 1,
            currency=self.currency,
            unit=self.unit,
            source_file=self.pdf_path.name,
            extraction_method=self.extraction_method,
            y_coordinate=round(y, 2) if y is not None else None,
            metadata=metadata or {},
        )


# Keep result model beside the base API for a simple import surface.
