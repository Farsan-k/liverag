
import pytest
from uuid import uuid4

from app.crud import (
    create_document_with_chunks,
    save_document_chunks,
    get_all_document_chunks,
    delete_document,
)
from app.vector_store import (
    create_collection,
    sync_postgres_chunks_to_qdrant,
    sync_document_chunks_to_qdrant,
    COLLECTION_NAME,
)
from qdrant_client import QdrantClient
from qdrant_client.models import (
    Filter,
    FieldCondition,
    MatchValue,
)
from app.database import SessionLocal
from app.models import DocumentChunk


# --------------------------------------------------
# TEST HELPERS
# --------------------------------------------------

def get_document_points(document_id):
    """Return all Qdrant points belonging to one document."""

    client = QdrantClient(path="./qdrant_data")

    try:
        all_points = []
        offset = None

        document_filter = Filter(
            must=[
                FieldCondition(
                    key="document_id",
                    match=MatchValue(value=document_id),
                )
            ]
        )

        while True:
            points, next_offset = client.scroll(
                collection_name=COLLECTION_NAME,
                scroll_filter=document_filter,
                limit=100,
                offset=offset,
                with_payload=True,
                with_vectors=False,
            )

            all_points.extend(points)

            if next_offset is None:
                break

            offset = next_offset

        return all_points

    finally:
        client.close()


def cleanup_test_document(document_id):
    """Remove a test document and only its Qdrant vectors."""

    delete_document(document_id)

    client = QdrantClient(path="./qdrant_data")

    try:
        document_filter = Filter(
            must=[
                FieldCondition(
                    key="document_id",
                    match=MatchValue(value=document_id),
                )
            ]
        )

        points, _ = client.scroll(
            collection_name=COLLECTION_NAME,
            scroll_filter=document_filter,
            limit=10000,
            with_payload=False,
            with_vectors=False,
        )

        if points:
            client.delete(
                collection_name=COLLECTION_NAME,
                points_selector=[point.id for point in points],
                wait=True,
            )

    finally:
        client.close()


# --------------------------------------------------
# EXISTING TEST 1: CHANGED CHUNK SYNC
# --------------------------------------------------

def test_changed_chunk_sync():
    create_collection()

    document = create_document_with_chunks(
        title="Qdrant Sync Test",
        source="test",
        content="Initial content for testing synchronization.",
    )

    document_id = document["id"]
    chunk_index = 100
    original_text = "Original financial information."
    updated_text = "Updated financial information."

    try:
        save_document_chunks([
            {
                "document_id": document_id,
                "chunk_index": chunk_index,
                "text": original_text,
            }
        ])

        sync_postgres_chunks_to_qdrant()

        chunks = get_all_document_chunks()

        chunk = next(
            item
            for item in chunks
            if item["document_id"] == document_id
            and item["chunk_index"] == chunk_index
        )

        original_hash = chunk["content_hash"]

        client = QdrantClient(path="./qdrant_data")

        try:
            original_point = client.retrieve(
                collection_name=COLLECTION_NAME,
                ids=[chunk["id"]],
                with_payload=True,
                with_vectors=False,
            )[0]

            assert original_point.payload["text"] == original_text
            assert (
                original_point.payload["content_hash"]
                == original_hash
            )

        finally:
            client.close()

        save_document_chunks([
            {
                "document_id": document_id,
                "chunk_index": chunk_index,
                "text": updated_text,
            }
        ])

        sync_postgres_chunks_to_qdrant()

        updated_chunks = get_all_document_chunks()

        updated_chunk = next(
            item
            for item in updated_chunks
            if item["document_id"] == document_id
            and item["chunk_index"] == chunk_index
        )

        client = QdrantClient(path="./qdrant_data")

        try:
            updated_point = client.retrieve(
                collection_name=COLLECTION_NAME,
                ids=[updated_chunk["id"]],
                with_payload=True,
                with_vectors=False,
            )[0]

            assert updated_chunk["text"] == updated_text
            assert updated_point.payload["text"] == updated_text

            assert updated_chunk["content_hash"] != original_hash

            assert (
                updated_point.payload["content_hash"]
                == updated_chunk["content_hash"]
            )

        finally:
            client.close()

    finally:
        cleanup_test_document(document_id)
        sync_postgres_chunks_to_qdrant()


# --------------------------------------------------
# EXISTING TEST 2: DOCUMENT DELETION
# --------------------------------------------------

def test_document_deletion_removes_qdrant_vectors():
    create_collection()

    document = create_document_with_chunks(
        title="Qdrant Deletion Test",
        source="test",
        content="Temporary financial content for deletion testing.",
    )

    document_id = document["id"]

    try:
        sync_postgres_chunks_to_qdrant()

        points = get_document_points(document_id)

        assert len(points) > 0

        assert delete_document(document_id) is True

        sync_postgres_chunks_to_qdrant()

        points = get_document_points(document_id)

        assert len(points) == 0

        remaining_chunks = [
            chunk
            for chunk in get_all_document_chunks()
            if chunk["document_id"] == document_id
        ]

        assert remaining_chunks == []
        assert delete_document(document_id) is False

    finally:
        cleanup_test_document(document_id)
        sync_postgres_chunks_to_qdrant()


# --------------------------------------------------
# EXISTING TEST 3: METADATA-ONLY CHANGE
# --------------------------------------------------

def test_metadata_only_change_sync():
    create_collection()

    document = create_document_with_chunks(
        title="Qdrant Metadata Test",
        source="test",
        content="Temporary content for metadata synchronization testing.",
    )

    document_id = document["id"]
    original_index = 200
    updated_index = 201
    original_text = "Revenue increased during the financial year."

    try:
        save_document_chunks([
            {
                "document_id": document_id,
                "chunk_index": original_index,
                "text": original_text,
            }
        ])

        sync_postgres_chunks_to_qdrant()

        chunks = get_all_document_chunks()

        original_chunk = next(
            item for item in chunks
            if item["document_id"] == document_id
            and item["chunk_index"] == original_index
        )

        original_hash = original_chunk["content_hash"]
        chunk_id = original_chunk["id"]

        with SessionLocal.begin() as session:
            chunk = session.get(DocumentChunk, chunk_id)

            assert chunk is not None

            chunk.chunk_index = updated_index

        sync_postgres_chunks_to_qdrant()

        updated_chunks = get_all_document_chunks()

        updated_chunk = next(
            item for item in updated_chunks
            if item["id"] == chunk_id
        )

        assert updated_chunk["chunk_index"] == updated_index
        assert updated_chunk["text"] == original_text
        assert updated_chunk["content_hash"] == original_hash

        client = QdrantClient(path="./qdrant_data")

        try:
            points = client.retrieve(
                collection_name=COLLECTION_NAME,
                ids=[chunk_id],
                with_payload=True,
                with_vectors=False,
            )

            assert len(points) == 1

            point = points[0]

            assert point.payload["chunk_id"] == chunk_id
            assert point.payload["document_id"] == document_id
            assert point.payload["chunk_index"] == updated_index
            assert point.payload["text"] == original_text
            assert point.payload["content_hash"] == original_hash

        finally:
            client.close()

    finally:
        cleanup_test_document(document_id)
        sync_postgres_chunks_to_qdrant()


# --------------------------------------------------
# NEW TEST 4: DOCUMENT-SPECIFIC INITIAL SYNC
# --------------------------------------------------

def test_document_specific_initial_sync():
    create_collection()

    document = create_document_with_chunks(
        title="Document Specific Initial Sync",
        source="test",
        content=f"Unique initial synchronization content {uuid4()}",
    )

    document_id = document["id"]

    try:
        result = sync_document_chunks_to_qdrant(document_id)

        points = get_document_points(document_id)

        assert result["document_id"] == document_id
        assert result["status"] == "completed"
        assert result["total_chunks"] > 0
        assert result["created_or_updated"] > 0
        assert len(points) == result["total_chunks"]

        for point in points:
            assert point.payload["document_id"] == document_id
            assert point.payload["text"]

    finally:
        cleanup_test_document(document_id)


# --------------------------------------------------
# NEW TEST 5: UNCHANGED CHUNKS ARE SKIPPED
# --------------------------------------------------

def test_document_specific_sync_skips_unchanged_chunks():
    create_collection()

    document = create_document_with_chunks(
        title="Document Specific Unchanged Sync",
        source="test",
        content=f"Unique unchanged synchronization content {uuid4()}",
    )

    document_id = document["id"]

    try:
        first_result = sync_document_chunks_to_qdrant(document_id)

        assert first_result["created_or_updated"] > 0

        second_result = sync_document_chunks_to_qdrant(document_id)

        assert second_result["document_id"] == document_id
        assert second_result["status"] == "completed"
        assert second_result["created_or_updated"] == 0
        assert (
            second_result["skipped"]
            == second_result["total_chunks"]
        )
        assert second_result["obsolete_removed"] == 0

    finally:
        cleanup_test_document(document_id)


# --------------------------------------------------
# NEW TEST 6: DOCUMENT ISOLATION AND OBSOLETE VECTORS
# --------------------------------------------------

def test_document_specific_sync_preserves_other_documents():
    create_collection()

    document_a = create_document_with_chunks(
        title="Document A Isolation Test",
        source="test",
        content=f"Unique document A content {uuid4()}",
    )

    document_b = create_document_with_chunks(
        title="Document B Isolation Test",
        source="test",
        content=f"Unique document B content {uuid4()}",
    )

    document_a_id = document_a["id"]
    document_b_id = document_b["id"]

    try:
        sync_document_chunks_to_qdrant(document_a_id)
        sync_document_chunks_to_qdrant(document_b_id)

        # Add an additional chunk to document A.
        save_document_chunks([
            {
                "document_id": document_a_id,
                "chunk_index": 9999,
                "text": f"Temporary obsolete chunk {uuid4()}",
            }
        ])

        sync_document_chunks_to_qdrant(document_a_id)

        chunks_a = [
            chunk
            for chunk in get_all_document_chunks()
            if chunk["document_id"] == document_a_id
            and chunk["chunk_index"] == 9999
        ]

        assert len(chunks_a) == 1

        obsolete_chunk_id = chunks_a[0]["id"]

        # Remove only the extra PostgreSQL chunk.
        with SessionLocal.begin() as session:
            chunk = session.get(DocumentChunk, obsolete_chunk_id)

            assert chunk is not None

            session.delete(chunk)

        # Synchronize document A again.
        result = sync_document_chunks_to_qdrant(document_a_id)

        assert result["obsolete_removed"] == 1

        # The obsolete vector belonging to A must be gone.
        client = QdrantClient(path="./qdrant_data")

        try:
            obsolete_points = client.retrieve(
                collection_name=COLLECTION_NAME,
                ids=[obsolete_chunk_id],
                with_payload=True,
                with_vectors=False,
            )

            assert obsolete_points == []

        finally:
            client.close()

        # Document B must remain untouched.
        points_b = get_document_points(document_b_id)

        assert len(points_b) > 0

        assert all(
            point.payload["document_id"] == document_b_id
            for point in points_b
        )

    finally:
        cleanup_test_document(document_a_id)
        cleanup_test_document(document_b_id)


# --------------------------------------------------
# NEW TEST 7: EMPTY CHUNK SAFETY GUARD
# --------------------------------------------------

def test_document_specific_sync_rejects_empty_chunks():
    create_collection()

    document = create_document_with_chunks(
        title="Empty Chunk Safety Test",
        source="test",
        content=f"Unique empty chunk protection content {uuid4()}",
    )

    document_id = document["id"]

    try:
        # First create the Qdrant vectors.
        sync_document_chunks_to_qdrant(document_id)

        original_points = get_document_points(document_id)

        assert len(original_points) > 0

        original_point_ids = {
            point.id for point in original_points
        }

        # Remove all PostgreSQL chunks for this document.
        with SessionLocal.begin() as session:
            session.query(DocumentChunk).filter(
                DocumentChunk.document_id == document_id
            ).delete(synchronize_session=False)

        # The sync must stop rather than deleting existing vectors.
        with pytest.raises(RuntimeError, match="No PostgreSQL chunks"):
            sync_document_chunks_to_qdrant(document_id)

        remaining_points = get_document_points(document_id)

        remaining_point_ids = {
            point.id for point in remaining_points
        }

        assert remaining_point_ids == original_point_ids

    finally:
        cleanup_test_document(document_id)


if __name__ == "__main__":
    test_changed_chunk_sync()
