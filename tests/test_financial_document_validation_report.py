
import pytest

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app import crud
from app.database import Base
from app.models import FinancialDocument


@pytest.fixture
def validation_report_db(monkeypatch):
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

    document = FinancialDocument(
        original_filename="apple_fy2025.pdf",
        storage_path="financial_documents/apple_fy2025.pdf",
        file_type="pdf",
        file_hash="test_validation_report_hash",
        company="Apple Inc.",
        metrics_extraction_status="completed",
        narrative_indexing_status="completed",
    )

    session.add(document)
    session.commit()

    document_id = document.id

    try:
        yield {
            "document_id": document_id,
            "session": session,
        }
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_save_statement_validation_report(validation_report_db):
    document_id = validation_report_db["document_id"]

    report = {
        "status": "passed",
        "passed": 4,
        "failed": 0,
        "skipped": 2,
        "checks": [
            {
                "name": "accounting_equation",
                "fiscal_year": 2025,
                "status": "PASS",
                "calculated": "1000",
                "reported": "1000",
                "difference": "0",
            }
        ],
        "skipped_checks": ["missing_equity"],
    }

    result = crud.update_financial_document_statement_validation_report(
        document_id,
        report,
    )

    assert result is not None
    assert result["id"] == document_id
    assert result["statement_validation_report"] == report


def test_retrieve_statement_validation_report(validation_report_db):
    document_id = validation_report_db["document_id"]

    report = {
        "status": "failed",
        "passed": 2,
        "failed": 1,
        "skipped": 0,
        "checks": [],
        "skipped_checks": [],
    }

    crud.update_financial_document_statement_validation_report(
        document_id,
        report,
    )

    document = crud.get_financial_document(document_id)

    assert document is not None
    assert document["statement_validation_report"] == report


def test_clear_statement_validation_report(validation_report_db):
    document_id = validation_report_db["document_id"]

    report = {
        "status": "passed",
        "passed": 3,
        "failed": 0,
        "skipped": 0,
        "checks": [],
        "skipped_checks": [],
    }

    crud.update_financial_document_statement_validation_report(
        document_id,
        report,
    )

    result = crud.update_financial_document_statement_validation_report(
        document_id,
        None,
    )

    assert result is not None
    assert result["statement_validation_report"] is None

    document = crud.get_financial_document(document_id)

    assert document["statement_validation_report"] is None


def test_update_report_for_missing_document_returns_none(
    validation_report_db,
):
    result = crud.update_financial_document_statement_validation_report(
        999999,
        {"status": "passed"},
    )

    assert result is None
