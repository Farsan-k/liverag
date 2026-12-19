
from uuid import uuid4
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError

from app.database import SessionLocal
from app.models import (
    Document,
    DocumentChunk,
    FinancialDocument,
)
from app.crud import (
    create_document_with_chunks,
    delete_document,
    update_document,
)
from app.hashing import calculate_content_hash
from app.narrative import service as narrative_service


def test_new_document_is_created_with_content_hash():
    content = f"Unique financial report {uuid4()}"

    document = create_document_with_chunks(
        title="Financial Report",
        source="Reuters",
        content=content,
    )

    try:
        assert document["id"] is not None
        assert document["content_hash"] == calculate_content_hash(content)
        assert document["duplicate"] is False
        assert document["chunks_created"] > 0

    finally:
        delete_document(document["id"])


def test_duplicate_content_returns_existing_document():
    content = f"Apple revenue report {uuid4()}"

    first_document = create_document_with_chunks(
        title="Apple Earnings Report",
        source="Reuters",
        content=content,
    )

    try:
        second_document = create_document_with_chunks(
            title="Apple Quarterly Results",
            source="Bloomberg",
            content=content,
        )

        assert second_document["id"] == first_document["id"]
        assert second_document["duplicate"] is True
        assert second_document["chunks_created"] == 0
        assert second_document["chunks_saved"] == 0

        # The original document's metadata remains unchanged.
        assert second_document["title"] == "Apple Earnings Report"
        assert second_document["source"] == "Reuters"

    finally:
        delete_document(first_document["id"])


def test_different_content_creates_separate_documents():
    first_content = f"Apple report {uuid4()}"
    second_content = f"Microsoft report {uuid4()}"

    first_document = create_document_with_chunks(
        title="Apple Report",
        source="Reuters",
        content=first_content,
    )

    second_document = create_document_with_chunks(
        title="Microsoft Report",
        source="Bloomberg",
        content=second_content,
    )

    try:
        assert first_document["id"] != second_document["id"]
        assert first_document["duplicate"] is False
        assert second_document["duplicate"] is False

        assert (
            first_document["content_hash"]
            != second_document["content_hash"]
        )

    finally:
        delete_document(first_document["id"])
        delete_document(second_document["id"])


def test_update_rejects_content_already_owned_by_another_document():
    content_a = f"Original document A {uuid4()}"
    content_b = f"Original document B {uuid4()}"

    document_a = create_document_with_chunks(
        title="Document A",
        source="Reuters",
        content=content_a,
    )

    document_b = create_document_with_chunks(
        title="Document B",
        source="Bloomberg",
        content=content_b,
    )

    try:
        with pytest.raises(IntegrityError):
            update_document(
                document_id=document_a["id"],
                title=None,
                source=None,
                content=content_b,
            )

        # Verify the failed update did not change Document A.
        from app.crud import get_document

        unchanged_document = get_document(document_a["id"])

        assert unchanged_document.content == content_a
        assert unchanged_document.content_hash == calculate_content_hash(
            content_a
        )

    finally:
        delete_document(document_a["id"])
        delete_document(document_b["id"])


def test_concurrent_duplicate_uploads_create_only_one_document():
    content = f"Concurrent financial report {uuid4()}"
    barrier = Barrier(2)

    def upload_document():
        barrier.wait(timeout=10)

        return create_document_with_chunks(
            title="Concurrent Report",
            source="Reuters",
            content=content,
        )

    with ThreadPoolExecutor(max_workers=2) as executor:
        futures = [
            executor.submit(upload_document)
            for _ in range(2)
        ]

        results = [
            future.result(timeout=30)
            for future in futures
        ]

    document_ids = {
        result["id"]
        for result in results
    }

    duplicate_flags = sorted(
        result["duplicate"]
        for result in results
    )

    try:
        assert len(document_ids) == 1
        assert duplicate_flags == [False, True]

    finally:
        delete_document(results[0]["id"])


def test_financial_pdfs_get_independent_document_identities(monkeypatch):
    """
    Different financial uploads must receive separate Document
    records even when their extracted text is identical.

    Re-indexing the same financial upload must reuse its Document.
    """

    unique_id = uuid4().hex

    financial_document_ids = []
    document_ids = set()

    # Mock storage: pretend both PDF files exist.
    class FakeStorage:
        def file_exists(self, storage_path):
            return True

    # Both PDFs return exactly the same extracted text.
    shared_pages = [
        {
            "page_number": 1,
            "text": (
                "Apple reported strong revenue growth "
                "during the fiscal year."
            ),
            "character_count": 60,
            "has_text": True,
        }
    ]

    def fake_extract_pdf_text(storage_path):
        return {
            "filename": storage_path,
            "metadata": {},
            "total_pages": 1,
            "pages": shared_pages,
        }

    # Replace external storage, PDF extraction and Qdrant sync.
    monkeypatch.setattr(
        narrative_service,
        "get_storage_service",
        lambda: FakeStorage(),
    )

    monkeypatch.setattr(
        narrative_service,
        "extract_pdf_text",
        fake_extract_pdf_text,
    )

    monkeypatch.setattr(
        narrative_service,
        "sync_document_chunks_to_qdrant",
        lambda document_id: None,
    )

    try:
        # STEP 1: Create two different financial uploads.

        with SessionLocal.begin() as session:
            first_financial_document = FinancialDocument(
                original_filename="apple_report_1.pdf",
                storage_path=(
                    f"test/{unique_id}/apple_report_1.pdf"
                ),
                file_type="pdf",
                file_hash=uuid4().hex,
                narrative_indexing_status="pending",
            )

            second_financial_document = FinancialDocument(
                original_filename="apple_report_2.pdf",
                storage_path=(
                    f"test/{unique_id}/apple_report_2.pdf"
                ),
                file_type="pdf",
                file_hash=uuid4().hex,
                narrative_indexing_status="pending",
            )

            session.add_all([
                first_financial_document,
                second_financial_document,
            ])

            session.flush()

            first_id = first_financial_document.id
            second_id = second_financial_document.id

            financial_document_ids.extend([
                first_id,
                second_id,
            ])

        # STEP 2: Index the first financial PDF.

        first_result = (
            narrative_service.index_financial_document(first_id)
        )

        document_ids.add(first_result["document_id"])

        # STEP 3: Index the second financial PDF.

        second_result = (
            narrative_service.index_financial_document(second_id)
        )

        document_ids.add(second_result["document_id"])

        # STEP 4: Verify independent document identities.

        assert (
            first_result["document_id"]
            != second_result["document_id"]
        )

        assert (
            first_result["narrative_indexing_status"]
            == "completed"
        )

        assert (
            second_result["narrative_indexing_status"]
            == "completed"
        )

        with SessionLocal() as session:
            first_document = session.get(
                Document,
                first_result["document_id"],
            )

            second_document = session.get(
                Document,
                second_result["document_id"],
            )

            assert first_document is not None
            assert second_document is not None

            # Both documents have identical extracted content.
            assert (
                first_document.content
                == second_document.content
            )

            # Their content hashes should therefore be identical.
            assert (
                first_document.content_hash
                == second_document.content_hash
            )

            # Their identity keys must remain independent.
            assert (
                first_document.document_key
                == f"financial_pdf:{first_id}"
            )

            assert (
                second_document.document_key
                == f"financial_pdf:{second_id}"
            )

            # Verify each financial upload links to its own Document.
            first_financial = session.get(
                FinancialDocument,
                first_id,
            )

            second_financial = session.get(
                FinancialDocument,
                second_id,
            )

            assert (
                first_financial.document_id
                == first_document.id
            )

            assert (
                second_financial.document_id
                == second_document.id
            )

        # STEP 5: Re-index the first PDF.

        repeated_result = (
            narrative_service.index_financial_document(first_id)
        )

        document_ids.add(repeated_result["document_id"])

        assert (
            repeated_result["document_id"]
            == first_result["document_id"]
        )

        assert (
            repeated_result["narrative_indexing_status"]
            == "completed"
        )

    finally:
        # Clean up test records without affecting existing documents.

        with SessionLocal.begin() as session:
            financial_records = session.execute(
                select(
                    FinancialDocument.id,
                    FinancialDocument.document_id,
                ).where(
                    FinancialDocument.id.in_(
                        financial_document_ids
                    )
                )
            ).all()

            for record in financial_records:
                if record.document_id is not None:
                    document_ids.add(record.document_id)

            session.execute(
                delete(FinancialDocument).where(
                    FinancialDocument.id.in_(
                        financial_document_ids
                    )
                )
            )

            if document_ids:
                session.execute(
                    delete(DocumentChunk).where(
                        DocumentChunk.document_id.in_(
                            document_ids
                        )
                    )
                )

                session.execute(
                    delete(Document).where(
                        Document.id.in_(document_ids)
                    )
                )
