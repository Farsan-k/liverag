
from datetime import date
from decimal import Decimal
from pathlib import Path

from app.analysis.extraction import ExtractionRequest, ExtractionResult
from app.analysis.schemas import (
    FinancialEvidence,
    FinancialMetric,
    ReportingPeriod,
    SourceProvenance,
)

from financial_extraction.financial_extraction.registry import (
    get_extractor,
)


class PDFBalanceSheetExtractor:
    """
    Adapter connecting specialist and generic PDF extractors
    to the application's standardized FinancialMetric interface.

    Specialist profiles:
      - Microsoft FY2025 10-K
      - Apple FY2025 10-K

    Generic fallback:
      - Other financial PDF documents
    """

    source_type = "pdf"
    supported_extensions = (".pdf",)

    PROFILES = {
        "microsoft": {
            "aliases": {
                "microsoft",
                "microsoft corporation",
                "msft",
            },
            "page_number": 50,
            "years": ("2025", "2024"),
            "currency": "USD",
            "unit": "millions",
            "period_ends": {
                "2025": date(2025, 6, 30),
                "2024": date(2024, 6, 30),
            },
        },
        "apple": {
            "aliases": {
                "apple",
                "apple inc.",
                "aapl",
            },
            "page_number": 33,
            "years": ("2025", "2024"),
            "currency": "USD",
            "unit": "millions",
            "period_ends": {
                "2025": date(2025, 9, 27),
                "2024": date(2024, 9, 28),
            },
        },
    }

    METRIC_ALIASES = {
        "total shareholders' equity": "Total Stockholders' Equity",
        "total shareholdersâ€™ equity": "Total Stockholders' Equity",
        "total stockholdersâ€™ equity": "Total Stockholders' Equity",
        "total liabilities and shareholders' equity":
            "Total Liabilities and Stockholders' Equity",
        "total liabilities and stockholdersâ€™ equity":
            "Total Liabilities and Stockholders' Equity",
    }

    def _get_profile(self, company: str | None):
        normalized = (company or "").strip().casefold()

        for profile in self.PROFILES.values():
            if normalized in profile["aliases"]:
                return profile

        return None

    @staticmethod
    def _canonical_metric(metric: str) -> str:
        normalized = " ".join(metric.strip().split())
        key = normalized.casefold()

        aliases = PDFBalanceSheetExtractor.METRIC_ALIASES

        if key in aliases:
            return aliases[key]

        if key.startswith("accounts receivable, net of allowance"):
            return "Accounts Receivable"

        if key.startswith("property and equipment, net of accumulated"):
            return "Property and Equipment, Net"

        return normalized

    def _extract_specialist(
        self,
        request: ExtractionRequest,
        file_path: Path,
        profile: dict,
    ) -> ExtractionResult:

        if request.start_date is not None or request.end_date is not None:
            raise ValueError(
                "Date-range filtering is not supported by the current "
                "annual balance-sheet PDF profiles."
            )

        company_key = next(
            key
            for key, value in self.PROFILES.items()
            if value is profile
        )

        extractor = get_extractor(
            company=company_key,
            pdf_path=file_path,
            page_number=profile["page_number"],
            years=profile["years"],
        )

        extracted = extractor.extract()

        metrics = []

        for record in extracted.records:
            for year, raw_value in record.values.items():

                if year not in profile["period_ends"]:
                    continue

                period_end = profile["period_ends"][year]

                metric = FinancialMetric(
                    company=record.company,
                    metric=self._canonical_metric(record.metric),
                    value=Decimal(str(raw_value)),
                    unit=record.unit,
                    currency=record.currency,
                    period=ReportingPeriod(
                        label=f"FY{year}",
                        period_type="instant",
                        instant_date=period_end,
                        fiscal_year=int(year),
                        fiscal_period="FY",
                        period_scope="unknown",
                    ),
                    source=SourceProvenance(
                        source_type="pdf",
                        source_document_id=request.source_document_id,
                        filename=file_path.name,
                        page_number=record.page_number,
                        source_reference=record.source_label,
                    ),
                    evidence=FinancialEvidence(
                        text=str(raw_value),
                        original_label=record.source_label,
                        extraction_method=record.extraction_method,
                        metadata={
                            "y_coordinate": record.y_coordinate,
                            "currency": record.currency,
                            "unit": record.unit,
                            "extraction_metadata": record.metadata,
                            "fiscal_year": int(year),
                            "original_company_metric": record.metric,
                        },
                    ),
                )

                metrics.append(metric)

        if not metrics:
            raise ValueError(
                f"No financial metrics were extracted from {file_path.name}."
            )

        return ExtractionResult(
            source_type="pdf",
            filename=file_path.name,
            metrics=metrics,
            warnings=[],
            metadata={
                "company": extracted.company,
                "page_number": extracted.page_number,
                "years": extracted.years,
                "record_count": len(extracted.records),
                "metric_count": len(metrics),
                "currency": profile["currency"],
                "unit": profile["unit"],
                "extraction_method": "company_specific_pdf_adapter",
                "validation_status": "not_yet_validated",
            },
        )

    def _extract_generic(
        self,
        request: ExtractionRequest,
        file_path: Path,
    ) -> ExtractionResult:

        if request.start_date is not None or request.end_date is not None:
            raise ValueError(
                "Date-range filtering is not supported by the current "
                "generic PDF extractor."
            )

        extractor = get_extractor(
            company=request.company,
            pdf_path=file_path,
        )

        extracted = extractor.extract()

        metrics = []

        company_name = (
            (request.company or "").strip()
            or (
                extracted.company
                if extracted.company != "Unknown"
                else None
            )
        )

        for record in extracted.records:
            for year, raw_value in record.values.items():

                currency = (
                    record.currency
                    if record.currency != "UNKNOWN"
                    else None
                )

                metric = FinancialMetric(
                    company=company_name,
                    metric=record.metric,
                    value=Decimal(str(raw_value)),
                    unit=record.unit,
                    currency=currency,
                    period=ReportingPeriod(
                        label=f"FY{year}",
                        period_type="unknown",
                        fiscal_year=int(year),
                        fiscal_period="FY",
                        period_scope="unknown",
                    ),
                    source=SourceProvenance(
                        source_type="pdf",
                        source_document_id=request.source_document_id,
                        filename=file_path.name,
                        page_number=record.page_number,
                        source_reference=record.source_label,
                    ),
                    evidence=FinancialEvidence(
                        text=str(raw_value),
                        original_label=record.source_label,
                        extraction_method=record.extraction_method,
                        metadata={
                            "currency": currency,
                            "unit": record.unit,
                            "extraction_metadata": record.metadata,
                            "fiscal_year": int(year),
                            "statement_type": record.metadata.get(
                                "statement_type"
                            ),
                        },
                    ),
                )

                metrics.append(metric)

        if not metrics:
            raise ValueError(
                f"No financial metrics were extracted from {file_path.name}."
            )

        return ExtractionResult(
            source_type="pdf",
            filename=file_path.name,
            metrics=metrics,
            warnings=[],
            metadata={
                "company": company_name,
                "years": extracted.years,
                "record_count": len(extracted.records),
                "metric_count": len(metrics),
                "pages_processed": extracted.metadata.get(
                    "pages_processed",
                    [],
                ),
                "extraction_method": "generic_pdf_adapter",
                "validation_status": "not_yet_validated",
            },
        )

    def extract(
        self,
        request: ExtractionRequest,
    ) -> ExtractionResult:

        file_path = Path(request.file_path)

        if not file_path.exists():
            raise FileNotFoundError(
                f"Financial PDF not found: {file_path}"
            )

        if file_path.suffix.lower() != ".pdf":
            raise ValueError(
                "PDFBalanceSheetExtractor only supports PDF files."
            )

        profile = self._get_profile(request.company)

        if profile is not None:
            return self._extract_specialist(
                request,
                file_path,
                profile,
            )

        return self._extract_generic(
            request,
            file_path,
        )
