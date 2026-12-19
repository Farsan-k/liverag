from decimal import Decimal

import app.analysis.pdf_adapter as pdf_adapter
from app.analysis.extraction import ExtractionRequest


def test_generic_pdf_adapter_converts_records_to_metrics(
    tmp_path,
    monkeypatch,
):
    pdf_path = tmp_path / "northstar_report.pdf"
    pdf_path.write_bytes(b"fake pdf")

    class FakeRecord:
        company = "Northstar"
        metric = "Revenue"
        values = {
            "2025": Decimal("12.4"),
            "2024": Decimal("10.8"),
        }
        unit = "millions"
        currency = "USD"
        page_number = 1
        source_label = "Revenue"
        extraction_method = "generic_pdf_table"
        metadata = {
            "statement_type": "income_statement",
        }

    class FakeResult:
        company = "Northstar"
        years = ["2025", "2024"]
        records = [FakeRecord()]
        metadata = {
            "pages_processed": [1],
        }

    class FakeExtractor:
        def extract(self):
            return FakeResult()

    monkeypatch.setattr(
        pdf_adapter,
        "get_extractor",
        lambda **kwargs: FakeExtractor(),
    )

    request = ExtractionRequest(
        file_path=pdf_path,
        company="Northstar",
        source_document_id=74,
    )

    result = pdf_adapter.PDFBalanceSheetExtractor().extract(request)

    assert result.source_type == "pdf"
    assert result.filename == "northstar_report.pdf"
    assert len(result.metrics) == 2

    revenue_2025 = next(
        metric
        for metric in result.metrics
        if metric.period.fiscal_year == 2025
    )

    assert revenue_2025.company == "Northstar"
    assert revenue_2025.metric == "Revenue"
    assert revenue_2025.value == Decimal("12.4")
    assert revenue_2025.currency == "USD"
    assert revenue_2025.unit == "millions"
    assert revenue_2025.source.source_document_id == 74
    assert revenue_2025.source.page_number == 1
    assert revenue_2025.period.fiscal_period == "FY"
    assert revenue_2025.evidence.original_label == "Revenue"

    assert result.metadata["extraction_method"] == "generic_pdf_adapter"



def test_apple_uses_specialist_extractor(
    tmp_path,
    monkeypatch,
):
    from datetime import date

    pdf_path = tmp_path / "apple_10k.pdf"
    pdf_path.write_bytes(b"fake pdf")

    class FakeRecord:
        company = "Apple"
        metric = "Cash and Cash Equivalents"
        values = {
            "2025": Decimal("35934"),
        }
        unit = "millions"
        currency = "USD"
        page_number = 33
        source_label = "Cash and cash equivalents"
        extraction_method = "apple_balance_sheet"
        y_coordinate = 100
        metadata = {}

    class FakeResult:
        company = "Apple"
        years = ["2025", "2024"]
        page_number = 33
        records = [FakeRecord()]

    class FakeExtractor:
        def extract(self):
            return FakeResult()

    captured = {}

    def fake_get_extractor(**kwargs):
        captured.update(kwargs)
        return FakeExtractor()

    monkeypatch.setattr(
        pdf_adapter,
        "get_extractor",
        fake_get_extractor,
    )

    request = ExtractionRequest(
        file_path=pdf_path,
        company="Apple",
        source_document_id=75,
    )

    result = pdf_adapter.PDFBalanceSheetExtractor().extract(request)

    assert captured["company"] == "apple"
    assert captured["page_number"] == 33

    assert len(result.metrics) == 1

    metric = result.metrics[0]

    assert metric.company == "Apple"
    assert metric.value == Decimal("35934")
    assert metric.period.period_type == "instant"
    assert metric.period.instant_date == date(2025, 9, 27)
    assert metric.source.source_document_id == 75

    assert result.metadata["extraction_method"] == (
        "company_specific_pdf_adapter"
    )



def test_microsoft_uses_specialist_extractor(
    tmp_path,
    monkeypatch,
):
    from datetime import date

    pdf_path = tmp_path / "microsoft_10k.pdf"
    pdf_path.write_bytes(b"fake pdf")

    class FakeRecord:
        company = "Microsoft"
        metric = "Cash and Cash Equivalents"
        values = {"2025": Decimal("30000")}
        unit = "millions"
        currency = "USD"
        page_number = 50
        source_label = "Cash and cash equivalents"
        extraction_method = "microsoft_balance_sheet"
        y_coordinate = 100
        metadata = {}

    class FakeResult:
        company = "Microsoft"
        years = ["2025", "2024"]
        page_number = 50
        records = [FakeRecord()]

    class FakeExtractor:
        def extract(self):
            return FakeResult()

    captured = {}

    def fake_get_extractor(**kwargs):
        captured.update(kwargs)
        return FakeExtractor()

    monkeypatch.setattr(
        pdf_adapter,
        "get_extractor",
        fake_get_extractor,
    )

    request = ExtractionRequest(
        file_path=pdf_path,
        company="Microsoft",
        source_document_id=76,
    )

    result = pdf_adapter.PDFBalanceSheetExtractor().extract(request)

    assert captured["company"] == "microsoft"
    assert captured["page_number"] == 50

    metric = result.metrics[0]

    assert metric.company == "Microsoft"
    assert metric.value == Decimal("30000")
    assert metric.period.period_type == "instant"
    assert metric.period.instant_date == date(2025, 6, 30)
    assert metric.source.source_document_id == 76

    assert result.metadata["extraction_method"] == (
        "company_specific_pdf_adapter"
    )



import pytest


def test_rejects_missing_pdf_file():
    request = ExtractionRequest(
        file_path="missing_report.pdf",
        company="Northstar",
    )

    with pytest.raises(FileNotFoundError):
        pdf_adapter.PDFBalanceSheetExtractor().extract(request)


def test_rejects_unsupported_file_extension(tmp_path):
    file_path = tmp_path / "report.xlsx"
    file_path.write_text("test")

    request = ExtractionRequest(
        file_path=file_path,
        company="Northstar",
    )

    with pytest.raises(ValueError, match="only supports PDF"):
        pdf_adapter.PDFBalanceSheetExtractor().extract(request)


def test_rejects_generic_pdf_without_metrics(
    tmp_path,
    monkeypatch,
):
    pdf_path = tmp_path / "empty_report.pdf"
    pdf_path.write_bytes(b"fake pdf")

    class FakeResult:
        company = "Northstar"
        years = []
        records = []
        metadata = {"pages_processed": [1]}

    class FakeExtractor:
        def extract(self):
            return FakeResult()

    monkeypatch.setattr(
        pdf_adapter,
        "get_extractor",
        lambda **kwargs: FakeExtractor(),
    )

    request = ExtractionRequest(
        file_path=pdf_path,
        company="Northstar",
    )

    with pytest.raises(ValueError, match="No financial metrics"):
        pdf_adapter.PDFBalanceSheetExtractor().extract(request)