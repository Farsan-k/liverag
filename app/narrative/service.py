
from sqlalchemy import delete, or_
from sqlalchemy.dialects.postgresql import insert

from app.database import SessionLocal
from app.models import Document, DocumentChunk, FinancialDocument
from app.crud import (
    get_financial_document,
    update_financial_document_narrative_status,
)
from app.storage.factory import get_storage_service
from app.pdf_extractor import extract_pdf_text
from app.financial_chunking import create_financial_pdf_chunks
from app.hashing import calculate_content_hash
from app.vector_store import sync_document_chunks_to_qdrant


def index_financial_document(
    financial_document_id: int,
) -> dict:
    """
    Extract, chunk, store and index a financial PDF document.

    Each FinancialDocument receives its own stable narrative
    Document identity, independent of extracted content.

    Supported balance-sheet pages use structured financial
    chunking. All remaining pages use generic PDF chunking.
    """

    # STEP 1: Retrieve financial document

    financial_document = get_financial_document(
        financial_document_id
    )

    if financial_document is None:
        raise ValueError(
            f"Financial document {financial_document_id} not found."
        )

    # STEP 2: Mark narrative indexing as processing

    update_financial_document_narrative_status(
        financial_document_id,
        "processing",
    )

    try:
        # STEP 3: Validate PDF and storage path

        if financial_document["file_type"].lower() != "pdf":
            raise ValueError(
                "Narrative indexing currently supports PDF files only."
            )

        storage = get_storage_service()
        storage_path = financial_document["storage_path"]

        if not storage.file_exists(storage_path):
            raise FileNotFoundError(
                f"Stored financial document not found: {storage_path}"
            )

        # STEP 4: Extract PDF text page by page

        extraction_result = extract_pdf_text(storage_path)
        pages = extraction_result["pages"]

        extracted_text = "\n\n".join(
            page["text"]
            for page in pages
            if page["text"].strip()
        )

        if not extracted_text.strip():
            raise ValueError(
                "No extractable text found in the PDF. "
                "Image-only PDFs are not supported by this extractor."
            )

        # STEP 5: Generate content hash and unique document identity

        document_content_hash = calculate_content_hash(
            extracted_text
        )

        document_key = (
            f"financial_pdf:{financial_document_id}"
        )

        # STEP 6: Create or reuse Document and save chunks

        chunks = []

        with SessionLocal.begin() as session:

            statement = (
                insert(Document)
                .values(
                    title=financial_document["original_filename"],
                    source="financial_pdf",
                    content=extracted_text,
                    content_hash=document_content_hash,
                    document_key=document_key,
                )
                .on_conflict_do_update(
                    constraint="uq_documents_document_key",
                    set_={
                        "title": financial_document["original_filename"],
                        "source": "financial_pdf",
                        "content": extracted_text,
                        "content_hash": document_content_hash,
                    },
                )
                .returning(Document.id)
            )

            document_id = session.execute(
                statement
            ).scalar_one()

            # Link FinancialDocument to its narrative Document

            financial_record = session.get(
                FinancialDocument,
                financial_document_id,
            )

            if financial_record is None:
                raise ValueError(
                    "Financial document disappeared during indexing."
                )

            financial_record.document_id = document_id

            # STEP 7: Generate structured and generic PDF chunks

            chunks = create_financial_pdf_chunks(
                pdf_path=storage_path,
                pages=pages,
                document_id=document_id,
            )

            if not chunks:
                raise ValueError(
                    "No chunks were generated from the PDF."
                )

            for chunk in chunks:
                chunk["content_hash"] = calculate_content_hash(
                    chunk["text"]
                )

            # STEP 8: Save chunks in PostgreSQL

            chunk_statement = insert(
                DocumentChunk
            ).values(chunks)

            chunk_statement = (
                chunk_statement
                .on_conflict_do_update(
                    constraint="uq_document_chunk_index",
                    set_={
                        "text": chunk_statement.excluded.text,
                        "content_hash": (
                            chunk_statement.excluded.content_hash
                        ),
                        "page_number": (
                            chunk_statement.excluded.page_number
                        ),
                    },
                    where=or_(
                        DocumentChunk.content_hash
                        != chunk_statement.excluded.content_hash,
                        DocumentChunk.page_number.is_distinct_from(
                            chunk_statement.excluded.page_number
                        ),
                    ),
                )
            )

            session.execute(chunk_statement)

            # Remove old chunks if the new extraction
            # generated fewer chunks.

            session.execute(
                delete(DocumentChunk).where(
                    DocumentChunk.document_id == document_id,
                    DocumentChunk.chunk_index >= len(chunks),
                )
            )

        # PostgreSQL transaction committed here.

        # STEP 9: Synchronize this document's chunks to Qdrant

        sync_document_chunks_to_qdrant(document_id)

        # STEP 10: Mark indexing as completed

        update_financial_document_narrative_status(
            financial_document_id,
            "completed",
        )

        return {
            "financial_document_id": financial_document_id,
            "document_id": document_id,
            "filename": financial_document["original_filename"],
            "total_pages": extraction_result["total_pages"],
            "chunks_created": len(chunks),
            "narrative_indexing_status": "completed",
        }

    except Exception:

        # STEP 11: Mark indexing as failed

        try:
            update_financial_document_narrative_status(
                financial_document_id,
                "failed",
            )
        except Exception:
            pass

        raise
