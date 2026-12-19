
from pathlib import Path

import pymupdf
import pytest

from app.financial_chunking import create_balance_sheet_chunks, create_financial_pdf_chunks

PROJECT_ROOT = Path(__file__).resolve().parents[1]

PDF_DIRECTORY = PROJECT_ROOT / "financial_documents" / "pdf"

PDF_MATCH = "98018972f30c41d889d37c9301cd6a3b_10K-Q4-2026-as-filed.pdf"

BALANCE_SHEET_PAGE = 37


@pytest.fixture
def balance_sheet_chunks():
    pdf_path = PDF_DIRECTORY / PDF_MATCH

    if not pdf_path.exists():
        pytest.skip("Apple FY2026 test PDF not found.")

    with pymupdf.open(pdf_path) as pdf:
        assert len(pdf) >= BALANCE_SHEET_PAGE

        page = pdf[BALANCE_SHEET_PAGE - 1]

        return create_balance_sheet_chunks(
            page=page,
            page_number=BALANCE_SHEET_PAGE,
        )


def test_generates_four_balance_sheet_chunks(balance_sheet_chunks):
    assert len(balance_sheet_chunks) == 4

    sections = [
        chunk["section"]
        for chunk in balance_sheet_chunks
    ]

    assert sections == [
        "Current Assets",
        "Non-current Assets",
        "Liabilities",
        "Shareholders' Equity",
    ]


def test_preserves_page_number_and_statement_metadata(
    balance_sheet_chunks,
):
    for chunk in balance_sheet_chunks:
        assert chunk["page_number"] == BALANCE_SHEET_PAGE
        assert chunk["statement_type"] == "balance_sheet"
        assert chunk["fiscal_years"] == ["2026", "2025"]
        assert chunk["text"].strip()


def test_extracts_current_and_non_current_assets(
    balance_sheet_chunks,
):
    current_assets = balance_sheet_chunks[0]["text"]
    non_current_assets = balance_sheet_chunks[1]["text"]

    assert "Total current assets" in current_assets
    assert "173,857" in current_assets
    assert "147,957" in current_assets

    assert "Total non-current assets" in non_current_assets
    assert "230,691" in non_current_assets
    assert "211,284" in non_current_assets

    assert "Total assets" in non_current_assets
    assert "404,548" in non_current_assets
    assert "359,241" in non_current_assets


def test_extracts_liabilities(balance_sheet_chunks):
    liabilities = balance_sheet_chunks[2]["text"]

    required_rows = [
        "Total current liabilities",
        "Total non-current liabilities",
        "Total liabilities",
    ]

    for row in required_rows:
        assert row in liabilities

    assert "292,455" in liabilities
    assert "285,508" in liabilities


def test_extracts_shareholders_equity(balance_sheet_chunks):
    equity = balance_sheet_chunks[3]["text"]

    assert "authorized;" in equity
    assert "104,815" in equity
    assert "93,568" in equity

    assert "Total shareholders’ equity" in equity
    assert "112,093" in equity
    assert "73,733" in equity

    assert "(14,264)" in equity
    assert "(6,422)" in equity


def test_preserves_complete_balance_sheet_totals(
    balance_sheet_chunks,
):
    complete_text = "\n".join(
        chunk["text"]
        for chunk in balance_sheet_chunks
    )

    assert "Total assets" in complete_text
    assert "Total liabilities" in complete_text
    assert "Total liabilities and shareholders’ equity" in complete_text



from app.financial_chunking import is_supported_balance_sheet_page


def test_detects_supported_balance_sheet():
    page_text = """
    Apple Inc.
    CONSOLIDATED BALANCE SHEETS
    Current assets:
    Non-current assets:
    Current liabilities:
    Shareholders’ equity:
    Total liabilities and shareholders’ equity
    """

    assert is_supported_balance_sheet_page(page_text) is True


def test_rejects_ordinary_pdf_page():
    page_text = (
        "Apple reported strong revenue growth "
        "during the fiscal year."
    )

    assert is_supported_balance_sheet_page(page_text) is False


def test_rejects_empty_page():
    assert is_supported_balance_sheet_page("") is False
    assert is_supported_balance_sheet_page("   ") is False



from app.financial_chunking import find_balance_sheet_pages


def test_finds_balance_sheet_pages():
    pages = [
        {
            "page_number": 1,
            "text": "Company introduction",
        },
        {
            "page_number": 37,
            "text": """
                CONSOLIDATED BALANCE SHEETS
                Current assets:
                Non-current assets:
                Current liabilities:
                Shareholders’ equity:
                Total liabilities and shareholders’ equity
            """,
        },
        {
            "page_number": 38,
            "text": "Management discussion",
        },
    ]

    detected = find_balance_sheet_pages(pages)

    assert len(detected) == 1
    assert detected[0]["page_number"] == 37


def test_returns_empty_when_no_balance_sheet_exists():
    pages = [
        {
            "page_number": 1,
            "text": "Company introduction",
        },
        {
            "page_number": 2,
            "text": "Revenue and expenses",
        },
    ]

    assert find_balance_sheet_pages(pages) == []



from app.financial_chunking import create_balance_sheet_chunks_from_pdf


def test_creates_chunks_from_detected_pdf_page():
    pdf_path = PDF_DIRECTORY / PDF_MATCH

    with pymupdf.open(pdf_path) as pdf:
        page = pdf[BALANCE_SHEET_PAGE - 1]

        page_text = page.get_text("text")

    extracted_pages = [
        {
            "page_number": BALANCE_SHEET_PAGE,
            "text": page_text,
        }
    ]

    chunks = create_balance_sheet_chunks_from_pdf(
        pdf_path=pdf_path,
        extracted_pages=extracted_pages,
    )

    assert len(chunks) == 4
    assert all(
        chunk["page_number"] == BALANCE_SHEET_PAGE
        for chunk in chunks
    )




def test_integrates_structured_balance_sheet_chunks():
    pdf_path = PDF_DIRECTORY / PDF_MATCH

    with pymupdf.open(pdf_path) as pdf:
        page_text = pdf[BALANCE_SHEET_PAGE - 1].get_text("text")

    pages = [{
        "page_number": BALANCE_SHEET_PAGE,
        "text": page_text,
    }]

    chunks = create_financial_pdf_chunks(
        pdf_path=pdf_path,
        pages=pages,
        document_id=123,
    )

    assert len(chunks) == 4
    assert [chunk["chunk_index"] for chunk in chunks] == [0, 1, 2, 3]
    assert all(chunk["document_id"] == 123 for chunk in chunks)
    assert all(chunk["page_number"] == BALANCE_SHEET_PAGE for chunk in chunks)


def test_preserves_generic_chunking_for_ordinary_pages():
    pages = [{
        "page_number": 1,
        "text": "Apple reported strong revenue growth during the fiscal year.",
    }]

    chunks = create_financial_pdf_chunks(
        pdf_path="unused.pdf",
        pages=pages,
        document_id=456,
    )

    assert len(chunks) >= 1
    assert chunks[0]["document_id"] == 456
    assert chunks[0]["page_number"] == 1
    assert "strong revenue growth" in chunks[0]["text"]


def test_combines_structured_and_generic_pages_in_order():
    pdf_path = PDF_DIRECTORY / PDF_MATCH

    with pymupdf.open(pdf_path) as pdf:
        balance_sheet_text = pdf[BALANCE_SHEET_PAGE - 1].get_text("text")

    pages = [
        {
            "page_number": 1,
            "text": "Company overview and business operations.",
        },
        {
            "page_number": BALANCE_SHEET_PAGE,
            "text": balance_sheet_text,
        },
        {
            "page_number": BALANCE_SHEET_PAGE + 1,
            "text": "Management discussion and financial performance.",
        },
    ]

    chunks = create_financial_pdf_chunks(
        pdf_path=pdf_path,
        pages=pages,
        document_id=789,
    )

    indexes = [chunk["chunk_index"] for chunk in chunks]

    assert indexes == list(range(len(chunks)))

    assert chunks[0]["page_number"] == 1

    balance_sheet_chunks = [
        chunk for chunk in chunks
        if chunk["page_number"] == BALANCE_SHEET_PAGE
    ]

    assert len(balance_sheet_chunks) == 4

    assert all(
        "Section:" in chunk["text"]
        for chunk in balance_sheet_chunks
    )

    assert chunks[-1]["page_number"] == BALANCE_SHEET_PAGE + 1

    assert all(
        chunk["document_id"] == 789
        for chunk in chunks
    )
