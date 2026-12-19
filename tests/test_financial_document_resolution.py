import hashlib
from decimal import Decimal

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app import crud
from app.database import Base
from app.models import (
    Company,
    Document,
    FinancialDocument,
    FinancialMetricRecord,
)


@pytest.fixture
def financial_resolution_db(monkeypatch):
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    Base.metadata.create_all(bind=engine)

    TestingSessionLocal = sessionmaker(
        bind=engine,
        autoflush=False,
        expire_on_commit=False,
    )

    monkeypatch.setattr(crud, "SessionLocal", TestingSessionLocal)

    session = TestingSessionLocal()

    company = Company(
        cik="0000320193",
        canonical_name="Apple Inc.",
        normalized_name="apple",
    )
    session.add(company)
    session.flush()

    def add_financial_document(
        name,
        fiscal_year=None,
        with_metrics=False,
    ):
        document = Document(
            title=name,
            source="financial_report",
            content=f"Content for {name}",
            content_hash=hashlib.sha256(name.encode()).hexdigest(),
            document_key=f"content:{hashlib.sha256(name.encode()).hexdigest()}",
        )
        session.add(document)
        session.flush()

        financial_document = FinancialDocument(
            document_id=document.id,
            original_filename=f"{name}.pdf",
            storage_path=f"financial_documents/{name}.pdf",
            file_type="pdf",
            file_hash=hashlib.sha256((name + "_financial").encode()).hexdigest(),
            company="Apple Inc.",
            expected_cik="0000320193",
            company_id=company.id,
            metrics_extraction_status=(
                "completed" if with_metrics else "pending"
            ),
            narrative_indexing_status="completed",
        )
        session.add(financial_document)
        session.flush()

        if with_metrics:
            metric = FinancialMetricRecord(
                source_document_id=financial_document.id,
                company_id=company.id,
                company="Apple Inc.",
                metric="Revenue",
                value=Decimal("1000000"),
                unit="USD",
                period_type="duration",
                source_type="sec_xbrl",
                provenance={},
                evidence={},
                fiscal_year=fiscal_year,
            )
            session.add(metric)
            session.flush()

        return financial_document, document

    try:
        yield {
            "session": session,
            "company": company,
            "add_document": add_financial_document,
        }
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_matching_year_includes_matching_and_narrative_only_documents(
    financial_resolution_db,
):
    add_document = financial_resolution_db["add_document"]

    fy2025, narrative_2025 = add_document(
        "apple_fy2025",
        fiscal_year=2025,
        with_metrics=True,
    )
    fy2024, _ = add_document(
        "apple_fy2024",
        fiscal_year=2024,
        with_metrics=True,
    )
    narrative_only, narrative_doc = add_document(
        "apple_narrative_only",
    )

    financial_resolution_db["session"].commit()

    result = crud.resolve_financial_document_ids(
        "Apple",
        ["FY2025"],
    )

    assert result["status"] == "resolved"
    assert result["document_ids"] == sorted([
        narrative_2025.id,
        narrative_doc.id,
    ])
    assert result["financial_document_ids"] == sorted([
        fy2025.id,
        narrative_only.id,
    ])
    assert fy2024.id not in result["financial_document_ids"]


def test_no_matching_year_excludes_wrong_year_metrics_documents(
    financial_resolution_db,
):
    add_document = financial_resolution_db["add_document"]

    wrong_year, _ = add_document(
        "apple_fy2024",
        fiscal_year=2024,
        with_metrics=True,
    )
    narrative_only, narrative_doc = add_document(
        "apple_narrative_only",
    )

    financial_resolution_db["session"].commit()

    result = crud.resolve_financial_document_ids(
        "Apple",
        ["FY2025"],
    )

    assert result["status"] == "resolved"
    assert result["document_ids"] == [narrative_doc.id]
    assert result["financial_document_ids"] == [narrative_only.id]
    assert wrong_year.id not in result["financial_document_ids"]


def test_no_matching_year_returns_no_matching_documents_when_only_wrong_year_exists(
    financial_resolution_db,
):
    add_document = financial_resolution_db["add_document"]

    wrong_year, _ = add_document(
        "apple_fy2024",
        fiscal_year=2024,
        with_metrics=True,
    )

    financial_resolution_db["session"].commit()

    result = crud.resolve_financial_document_ids(
        "Apple",
        ["FY2025"],
    )

    assert result["status"] == "no_matching_documents"
    assert result["document_ids"] == []
    assert result["financial_document_ids"] == []


def test_unknown_company_returns_not_found(financial_resolution_db):
    result = crud.resolve_financial_document_ids(
        "Unknown Company",
        ["FY2025"],
    )

    assert result["status"] == "not_found"
    assert result["company_id"] is None
    assert result["document_ids"] == []
    assert result["financial_document_ids"] == []


def test_blank_company_name_is_rejected():
    result = crud.resolve_financial_document_ids(" ", ["FY2025"])

    assert result["status"] == "company_not_provided"
    assert result["document_ids"] == []
    assert result["financial_document_ids"] == []
