
import logging
import re

from qdrant_client import QdrantClient
from qdrant_client.models import (
    Distance,
    VectorParams,
    Filter,
    FieldCondition,
    MatchValue,
)
from app.embeddings import generate_embedding
from qdrant_client.models import PointStruct
from app.crud import (
    get_all_document_chunks,
    search_keyword_chunks,
    get_chunk_metadata,
    resolve_financial_document_ids,
)
from app.hashing import calculate_content_hash
from sqlalchemy import select

from app.database import SessionLocal
from app.models import DocumentChunk

logger = logging.getLogger(__name__)

COLLECTION_NAME = "financial_documents"


def create_collection():
    client = QdrantClient(path="./qdrant_data")

    try:
        if not client.collection_exists(COLLECTION_NAME):
            client.create_collection(
                collection_name=COLLECTION_NAME,
                vectors_config=VectorParams(
                    size=384,
                    distance=Distance.COSINE,
                ),
            )
            logger.info("Collection created successfully")
        else:
            logger.info("Collection already exists")

        logger.info("Qdrant is ready for financial document embeddings")

    finally:
        client.close()



def search_embeddings(
    query: str,
    limit: int = 3,
    score_threshold: float | None = None,
    deduplicate_documents: bool = True,
    allowed_document_ids: list[int] | None = None,
    client=None,
):
    """
    Search Qdrant using semantic similarity.

    Optionally restrict results to specific PostgreSQL document IDs.
    """

    # --------------------------------------------------
    # STEP 1: Validate inputs
    # --------------------------------------------------

    if not query or not query.strip():
        return []

    if limit < 1:
        raise ValueError("limit must be at least 1")

    if (
        score_threshold is not None
        and not -1 <= score_threshold <= 1
    ):
        raise ValueError(
            "score_threshold must be between -1 and 1"
        )

    # An explicitly empty list means no documents are allowed.
    if allowed_document_ids is not None:

        if not allowed_document_ids:
            return []

        if any(
            not isinstance(document_id, int)
            or isinstance(document_id, bool)
            or document_id < 1
            for document_id in allowed_document_ids
        ):
            raise ValueError(
                "allowed_document_ids must contain positive integers"
            )

        allowed_document_ids = sorted(
            set(allowed_document_ids)
        )

    # --------------------------------------------------
    # STEP 2: Build Qdrant document filter
    # --------------------------------------------------

    document_filter = None

    if allowed_document_ids is not None:

        document_filter = Filter(
            should=[
                FieldCondition(
                    key="document_id",
                    match=MatchValue(value=document_id),
                )
                for document_id in allowed_document_ids
            ]
        )

    # --------------------------------------------------
    # STEP 3: Initialize Qdrant client
    # --------------------------------------------------

    owns_client = client is None
    if owns_client:
        client = QdrantClient(path="./qdrant_data")

    try:

        # Generate query embedding.
        query_vector = generate_embedding(query)

        # Retrieve additional candidates.
        candidate_limit = max(limit * 5, 20)

        results = client.query_points(
            collection_name=COLLECTION_NAME,
            query=query_vector,
            query_filter=document_filter,
            limit=candidate_limit,
            with_payload=True,
        ).points

        # --------------------------------------------------
        # STEP 4: Apply similarity threshold
        # --------------------------------------------------

        if score_threshold is not None:

            results = [
                result
                for result in results
                if result.score >= score_threshold
            ]

        # --------------------------------------------------
        # STEP 5: Sort by descending similarity
        # --------------------------------------------------

        results.sort(
            key=lambda result: result.score,
            reverse=True,
        )

        # --------------------------------------------------
        # STEP 6: Deduplicate documents when requested
        # --------------------------------------------------

        if deduplicate_documents:

            selected_results = []
            seen_document_ids = set()

            for result in results:

                payload = result.payload or {}
                document_id = payload.get("document_id")

                if document_id is not None:

                    if document_id in seen_document_ids:
                        continue

                    seen_document_ids.add(document_id)

                selected_results.append(result)

                if len(selected_results) >= limit:
                    break

        else:

            selected_results = results[:limit]

        # --------------------------------------------------
        # STEP 7: Log retrieval diagnostics safely
        # --------------------------------------------------

        logger.debug(
            "Semantic search query=%r retrieved=%d allowed_docs=%s",
            query,
            len(selected_results),
            allowed_document_ids,
        )

        return selected_results

    finally:
        if owns_client:
            client.close()




def store_embedding(
    text: str,
    chunk_id: int,
    document_id: int,
    chunk_index: int,
    content_hash: str | None = None,
    page_number: int | None = None,
    client=None,
):
    # Create a client only when one is not supplied.
    owns_client = client is None

    if owns_client:
        client = QdrantClient(path="./qdrant_data")

    try:
        # Generate embedding.
        vector = generate_embedding(text)

        # Calculate content hash if not provided.
        if content_hash is None:
            content_hash = calculate_content_hash(text)

        # Prepare Qdrant point.
        point = PointStruct(
            id=chunk_id,
            vector=vector,
            payload={
                "chunk_id": chunk_id,
                "document_id": document_id,
                "chunk_index": chunk_index,
                "page_number": page_number,
                "text": text,
                "content_hash": content_hash,
            },
        )

        # Insert or update the vector.
        client.upsert(
            collection_name=COLLECTION_NAME,
            points=[point],
            wait=True,
        )

        print(f"Stored embedding for chunk: {chunk_id}")

        return point

    finally:
        if owns_client:
            client.close()






def delete_document_embeddings(document_id: int):
    client = QdrantClient(path="./qdrant_data")

    try:
        client.delete(
            collection_name=COLLECTION_NAME,
            points_selector=Filter(
                must=[
                    FieldCondition(
                        key="document_id",
                        match=MatchValue(value=document_id),
                    )
                ]
            ),
            wait=True,
        )

        print(
            f"Deleted Qdrant embeddings for document: {document_id}"
        )

    finally:
        client.close()






def sync_postgres_chunks_to_qdrant():
    chunks = get_all_document_chunks()

    print(f"Found {len(chunks)} PostgreSQL chunks")

    client = QdrantClient(path="./qdrant_data")

    try:
        # 1. Read existing Qdrant points.
        qdrant_point_ids = set()
        offset = None

        while True:
            points, next_offset = client.scroll(
                collection_name=COLLECTION_NAME,
                limit=100,
                offset=offset,
                with_payload=False,
                with_vectors=False,
            )

            qdrant_point_ids.update(
                point.id for point in points
            )

            if next_offset is None:
                break

            offset = next_offset

        postgres_chunk_ids = {
            chunk["id"] for chunk in chunks
        }

        # 2. Protect against accidental deletion.
        if not chunks and qdrant_point_ids:
            raise RuntimeError(
                "PostgreSQL returned zero chunks, but Qdrant "
                "contains data. Synchronization stopped to "
                "prevent accidental deletion."
            )

        # 3. Remove obsolete Qdrant points.
        obsolete_ids = qdrant_point_ids - postgres_chunk_ids

        if obsolete_ids:
            client.delete(
                collection_name=COLLECTION_NAME,
                points_selector=list(obsolete_ids),
                wait=True,
            )

            print(
                f"Removed obsolete Qdrant vectors: "
                f"{len(obsolete_ids)}"
            )
        else:
            print("No obsolete Qdrant vectors found")

        # 4. Retrieve existing Qdrant payloads.
        existing_points = []

        for start in range(0, len(chunks), 100):
            batch = chunks[start:start + 100]

            existing_points.extend(
                client.retrieve(
                    collection_name=COLLECTION_NAME,
                    ids=[
                        chunk["id"] for chunk in batch
                    ],
                    with_payload=True,
                    with_vectors=False,
                )
            )

        existing_payloads = {
            point.id: (point.payload or {})
            for point in existing_points
        }

        # 5. Compare content and metadata.
        new_count = 0
        skipped_count = 0

        for chunk in chunks:
            chunk_id = chunk["id"]
            payload = existing_payloads.get(chunk_id)

            expected_payload = {
                "chunk_id": chunk["id"],
                "document_id": chunk["document_id"],
                "chunk_index": chunk["chunk_index"],
                "page_number": chunk["page_number"],
                "text": chunk["text"],
                "content_hash": chunk["content_hash"],
            }

            if payload == expected_payload:
                skipped_count += 1
                continue

            store_embedding(
                text=chunk["text"],
                chunk_id=chunk["id"],
                document_id=chunk["document_id"],
                chunk_index=chunk["chunk_index"],
                content_hash=chunk["content_hash"],
                page_number=chunk["page_number"],
                client=client,
            )

            new_count += 1

        print(f"Embeddings created or updated: {new_count}")
        print(f"Unchanged chunks skipped: {skipped_count}")
        print("PostgreSQL to Qdrant synchronization completed")

    finally:
        client.close()



def sync_document_chunks_to_qdrant(document_id: int):
    """
    Synchronize chunks belonging to one document from PostgreSQL
    to Qdrant.

    Creates or updates changed embeddings and removes obsolete
    Qdrant points belonging only to the specified document.

    Other documents in Qdrant remain untouched.
    """

    if document_id < 1:
        raise ValueError("document_id must be greater than zero.")

    # --------------------------------------------------
    # STEP 1: Retrieve chunks for the specified document
    # --------------------------------------------------

    with SessionLocal() as session:
        chunks = session.execute(
            select(DocumentChunk)
            .where(DocumentChunk.document_id == document_id)
            .order_by(DocumentChunk.chunk_index)
        ).scalars().all()

        chunks = [
            {
                "id": chunk.id,
                "document_id": chunk.document_id,
                "chunk_index": chunk.chunk_index,
                "text": chunk.text,
                "content_hash": chunk.content_hash,
                "page_number": chunk.page_number,
            }
            for chunk in chunks
        ]

    print(
        f"Found {len(chunks)} PostgreSQL chunks "
        f"for document {document_id}"
    )

    # Protect against accidentally deleting all vectors
    # if PostgreSQL returns no chunks.
    if not chunks:
        raise RuntimeError(
            f"No PostgreSQL chunks found for document {document_id}. "
            "Synchronization stopped to prevent accidental deletion."
        )

    client = QdrantClient(path="./qdrant_data")

    try:

        # --------------------------------------------------
        # STEP 2: Retrieve existing Qdrant points for this document
        # --------------------------------------------------

        existing_point_ids = set()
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
                with_payload=False,
                with_vectors=False,
            )

            existing_point_ids.update(
                point.id for point in points
            )

            if next_offset is None:
                break

            offset = next_offset

        # --------------------------------------------------
        # STEP 3: Identify obsolete Qdrant points
        # --------------------------------------------------

        postgres_chunk_ids = {
            chunk["id"] for chunk in chunks
        }

        obsolete_ids = (
            existing_point_ids - postgres_chunk_ids
        )

        if obsolete_ids:

            client.delete(
                collection_name=COLLECTION_NAME,
                points_selector=list(obsolete_ids),
                wait=True,
            )

            print(
                f"Removed obsolete vectors for document "
                f"{document_id}: {len(obsolete_ids)}"
            )

        else:
            print("No obsolete vectors found for this document")

        # --------------------------------------------------
        # STEP 4: Retrieve existing Qdrant payloads
        # --------------------------------------------------

        existing_points = []

        chunk_ids = list(postgres_chunk_ids)

        for start in range(0, len(chunk_ids), 100):

            batch_ids = chunk_ids[start:start + 100]

            existing_points.extend(
                client.retrieve(
                    collection_name=COLLECTION_NAME,
                    ids=batch_ids,
                    with_payload=True,
                    with_vectors=False,
                )
            )

        existing_payloads = {
            point.id: (point.payload or {})
            for point in existing_points
        }

        # --------------------------------------------------
        # STEP 5: Compare and synchronize chunks
        # --------------------------------------------------

        created_or_updated = 0
        skipped = 0

        for chunk in chunks:

            chunk_id = chunk["id"]

            content_hash = (
                chunk["content_hash"]
                or calculate_content_hash(chunk["text"])
            )

            expected_payload = {
                "chunk_id": chunk_id,
                "document_id": document_id,
                "chunk_index": chunk["chunk_index"],
                "page_number": chunk["page_number"],
                "text": chunk["text"],
                "content_hash": content_hash,
            }

            existing_payload = existing_payloads.get(chunk_id)

            # Skip unchanged chunks.
            if existing_payload == expected_payload:
                skipped += 1
                continue

            # Create or update the embedding.
            store_embedding(
                text=chunk["text"],
                chunk_id=chunk_id,
                document_id=document_id,
                chunk_index=chunk["chunk_index"],
                content_hash=content_hash,
                page_number=chunk["page_number"],
                client=client,
            )

            created_or_updated += 1

        # --------------------------------------------------
        # STEP 6: Display synchronization results
        # --------------------------------------------------

        print(
            f"Document ID: {document_id}"
        )

        print(
            f"Embeddings created or updated: {created_or_updated}"
        )

        print(
            f"Unchanged chunks skipped: {skipped}"
        )

        print(
            "Document-specific Qdrant synchronization completed."
        )

        return {
            "document_id": document_id,
            "total_chunks": len(chunks),
            "created_or_updated": created_or_updated,
            "skipped": skipped,
            "obsolete_removed": len(obsolete_ids),
            "status": "completed",
        }

    finally:
        client.close()



if __name__ == "__main__":
    create_collection()
    sync_postgres_chunks_to_qdrant()

    search_embeddings(
        query="How did Apple's revenue and earnings perform?"
    )








_GENERIC_ENTITY_STOPWORDS = {
    "what", "which", "who", "how", "why", "when", "where",
    "is", "was", "were", "are", "the", "a", "an", "and",
    "or", "to", "for", "of", "in", "on", "at", "by", "with",
    "did", "does", "do", "has", "have", "had", "from", "into",
    "compare", "comparison", "versus", "vs", "show", "give",
    "tell", "explain", "calculate", "compute", "much", "many",
    "company", "companies", "inc", "corp", "corporation",
    "revenue", "revenues", "sales", "net", "income", "profit",
    "gross", "operating", "margin", "margins", "percentage",
    "total", "assets", "current", "non", "liabilities", "equity",
    "cash", "flow", "flows", "activities", "investing", "financing",
    "generated", "used", "balance", "sheet", "consolidated",
    "statement", "statements", "operations", "comprehensive",
    "fiscal", "year", "years", "quarter", "quarterly", "first",
    "second", "third", "fourth", "report", "reported", "financial",
    "ratio", "ratios", "growth", "grew", "increase", "increased",
    "drove", "factors", "contributed", "perform", "performance",
    "geographic", "geography", "region", "regions", "regional",
    "segment", "segments", "announce", "announced",
}



def _apply_financial_reranking(
    query: str,
    fused_results: dict[int, dict],
) -> None:
    """Apply principled query-aware reranking across competing candidates."""

    query_lower = query.lower()

    geographic_terms = {
        "geographic", "geography", "region", "regions", "regional",
        "country", "countries", "location", "locations",
        "international", "worldwide",
    }

    financial_terms = {
        "revenue", "revenues", "sales", "growth", "grew",
        "increase", "increased", "performance", "profit", "income",
    }

    query_terms = {
        term.strip(".,!?;:'\"()[]{}")
        for term in query_lower.split()
    }

    geographic_financial_intent = (
        bool(query_terms & geographic_terms)
        and bool(query_terms & financial_terms)
    )

    requested_years = list(
        dict.fromkeys(
            re.findall(
                r"\b(?:fy\s*)?((?:19|20)\d{2})\b",
                query_lower,
                flags=re.IGNORECASE,
            )
        )
    )

    tokens = re.findall(r"[a-zA-Z][a-zA-Z0-9]+", query_lower)
    distinctive_entities = [
        t for t in dict.fromkeys(tokens)
        if t not in _GENERIC_ENTITY_STOPWORDS and len(t) >= 3
    ]

    wants_current_assets = bool(
        re.search(r"\bcurrent\s+assets\b", query_lower)
        and not re.search(r"\bnon[\s-]+current\s+assets\b", query_lower)
    )
    wants_non_current_assets = bool(
        re.search(r"\bnon[\s-]+current\s+assets\b", query_lower)
    )
    wants_total_assets = bool(re.search(r"\btotal\s+assets\b", query_lower))
    wants_liabilities = bool(
        re.search(r"\b(?:total|current|non[\s-]+current)?\s*liabilities\b", query_lower)
    )
    wants_operating_cf = bool(
        re.search(r"\boperating\s+activities\b|\boperating\s+cash\s+flow\b", query_lower)
    )
    wants_investing_cf = bool(
        re.search(r"\binvesting\s+activities\b|\binvesting\s+cash\s+flow\b", query_lower)
    )
    wants_net_income = bool(
        re.search(r"\bnet\s+income\b|\bnet\s+profit\b", query_lower)
    )
    wants_gross_margin = bool(
        re.search(r"\bgross\s+margin\b", query_lower)
    )
    wants_revenue = bool(
        re.search(
            r"\b(?:revenue|revenues|net sales|total sales)\b",
            query_lower,
        )
    )

    multi_candidate = len(fused_results) > 1

    for item in fused_results.values():
        item["rerank_score"] = item["rrf_score"]
        text = (item.get("text") or "").lower()
        title = (item.get("document_title") or "").lower()

        if geographic_financial_intent:
            has_geographic_context = any(
                term in text
                for term in [
                    "americas",
                    "europe",
                    "greater china",
                    "japan",
                    "asia pacific",
                ]
            )

            has_financial_evidence = any(
                term in text
                for term in [
                    "net sales",
                    "revenue",
                    "sales increased",
                    "higher net sales",
                    "segment operating performance",
                    "reportable segment",
                ]
            )

            is_entity_directory = any(
                marker in text
                for marker in [
                    "subsidiaries of",
                    "exhibit 21.1",
                    "jurisdiction of incorporation",
                ]
            )

            if has_geographic_context and has_financial_evidence:
                item["rerank_score"] += 0.01
            elif is_entity_directory:
                item["rerank_score"] -= 0.015
            elif has_geographic_context and not has_financial_evidence:
                item["rerank_score"] -= 0.005

        # Apply broader statement, entity, and boilerplate reranking when
        # multiple candidate chunks compete for top-K positions.
        if not multi_candidate:
            continue

        if not geographic_financial_intent:
            is_boilerplate = any(
                marker in text
                for marker in [
                    "exhibit 21.1",
                    "jurisdiction of incorporation",
                    "table of contents",
                    "pursuant to section 13 or 15(d)",
                    "forward-looking statements",
                ]
            )
            if is_boilerplate:
                item["rerank_score"] -= 0.015

        # Section-level balance sheet alignment.
        if wants_current_assets:
            if "section: current assets" in text:
                item["rerank_score"] += 0.01
            elif "section: non-current assets" in text and not wants_total_assets:
                item["rerank_score"] -= 0.006

        if wants_non_current_assets and "section: non-current assets" in text:
            item["rerank_score"] += 0.01

        if wants_total_assets and "total assets" in text:
            item["rerank_score"] += 0.006

        if wants_liabilities:
            if "section: liabilities" in text:
                item["rerank_score"] += 0.008
            if "total liabilities" in text:
                item["rerank_score"] += 0.006

        # Cash flow line-item alignment.
        if wants_operating_cf:
            if "cash generated by operating activities" in text:
                item["rerank_score"] += 0.012
            elif "statements of cash flows" in text:
                item["rerank_score"] += 0.003

        if wants_investing_cf:
            if (
                "cash generated by/(used in) investing activities" in text
                or "investing activities:" in text
            ):
                item["rerank_score"] += 0.012

        # Income statement / net income alignment.
        if wants_net_income:
            if "net income $" in text or "provision for income taxes" in text:
                item["rerank_score"] += 0.008
            if "statements of comprehensive income" in text and "net income" in text:
                item["rerank_score"] += 0.005

        # Gross margin percentage table alignment.
        if wants_gross_margin:
            if "total gross margin percentage" in text or "gross margin:" in text:
                item["rerank_score"] += 0.01

        # Income statement / revenue line-item alignment.
        if wants_revenue and not geographic_financial_intent:
            revenue_line_item_markers = [
                "total revenue",
                "total revenues",
                "total net sales",
                "net sales",
                "revenue:",
                "revenues:",
            ]

            if any(
                marker in text
                for marker in revenue_line_item_markers
            ):
                item["rerank_score"] += 0.012

        # Distinctive company / product entity alignment.
        if distinctive_entities:
            entity_hits = sum(
                1 for ent in distinctive_entities
                if ent in text or ent in title
            )
            if entity_hits > 0:
                item["rerank_score"] += min(0.015, 0.008 * entity_hits)

        # Fiscal year header / document alignment.
        if requested_years:
            for yr in requested_years:
                if f"fy{yr}" in text or f"fy{yr[-2:]}" in title or f"_{yr}" in title:
                    item["rerank_score"] += 0.004
                elif yr in text:
                    item["rerank_score"] += 0.002



def hybrid_search(
    query: str,
    limit: int = 5,
    rrf_k: int = 60,
    allowed_document_ids: list[int] | None = None,
    semantic_weight: float = 2.0,
    keyword_weight: float = 1.0,
    deduplicate_text: bool = True,
):
    """
    Combine Qdrant semantic search and PostgreSQL keyword search
    using Weighted Reciprocal Rank Fusion (WRRF).

    Semantic relevance receives greater weight, while keyword
    search provides additional supporting evidence.

    Applies query-aware reranking for financial statements,
    cash flows, entities, fiscal periods, and geographic segments.

    Optionally restrict both retrieval methods to specific documents.
    """

    # --------------------------------------------------
    # STEP 1: Validate inputs
    # --------------------------------------------------

    if not query or not query.strip():
        return []

    if limit < 1:
        raise ValueError("limit must be at least 1")

    if rrf_k < 1:
        raise ValueError("rrf_k must be at least 1")

    if semantic_weight <= 0:
        raise ValueError("semantic_weight must be greater than zero")

    if keyword_weight <= 0:
        raise ValueError("keyword_weight must be greater than zero")

    if allowed_document_ids is not None:

        if not allowed_document_ids:
            return []

        if any(
            not isinstance(document_id, int)
            or isinstance(document_id, bool)
            or document_id < 1
            for document_id in allowed_document_ids
        ):
            raise ValueError(
                "allowed_document_ids must contain positive integers"
            )

        allowed_document_ids = sorted(
            set(allowed_document_ids)
        )

    candidate_limit = max(limit * 5, 20)

    # --------------------------------------------------
    # STEP 2: Semantic search using Qdrant
    # --------------------------------------------------

    semantic_results = search_embeddings(
        query=query,
        limit=candidate_limit,
        deduplicate_documents=False,
        allowed_document_ids=allowed_document_ids,
    )

    # --------------------------------------------------
    # STEP 3: Keyword search using PostgreSQL
    # --------------------------------------------------

    keyword_results = search_keyword_chunks(
        query=query,
        limit=candidate_limit,
        allowed_document_ids=allowed_document_ids,
    )

    # --------------------------------------------------
    # STEP 4: Merge candidates using Weighted RRF
    # --------------------------------------------------

    fused_results = {}

    for rank, result in enumerate(semantic_results, start=1):

        payload = result.payload or {}
        chunk_id = payload.get("chunk_id", result.id)

        item = fused_results.setdefault(
            chunk_id,
            {
                "chunk_id": chunk_id,
                "document_id": payload.get("document_id"),
                "chunk_index": payload.get("chunk_index"),
                "page_number": payload.get("page_number"),
                "text": payload.get("text"),
                "semantic_rank": None,
                "keyword_rank": None,
                "semantic_score": None,
                "keyword_score": None,
                "rrf_score": 0.0,
            },
        )

        item["semantic_rank"] = rank
        item["semantic_score"] = result.score

        item["rrf_score"] += (
            semantic_weight / (rrf_k + rank)
        )

    for rank, result in enumerate(keyword_results, start=1):

        chunk_id = result["chunk_id"]

        item = fused_results.setdefault(
            chunk_id,
            {
                "chunk_id": chunk_id,
                "document_id": result["document_id"],
                "chunk_index": result["chunk_index"],
                "page_number": result.get("page_number"),
                "text": result["text"],
                "semantic_rank": None,
                "keyword_rank": None,
                "semantic_score": None,
                "keyword_score": None,
                "rrf_score": 0.0,
            },
        )

        item["keyword_rank"] = rank
        item["keyword_score"] = result["rank"]

        item["rrf_score"] += (
            keyword_weight / (rrf_k + rank)
        )

    # --------------------------------------------------
    # STEP 5: Retrieve authoritative metadata
    # --------------------------------------------------

    metadata = get_chunk_metadata(
        list(fused_results.keys())
    )

    for chunk_id, item in fused_results.items():
        item.update(metadata.get(chunk_id, {}))

    # --------------------------------------------------
    # STEP 6: Query-aware financial reranking
    # --------------------------------------------------

    _apply_financial_reranking(query, fused_results)

    # --------------------------------------------------
    # STEP 7: Sort using reranked score
    # --------------------------------------------------

    ranked_results = sorted(
        fused_results.values(),
        key=lambda item: (
            -item["rerank_score"],
            item["semantic_rank"]
            if item["semantic_rank"] is not None
            else float("inf"),
            item["chunk_id"],
        ),
    )

    # --------------------------------------------------
    # STEP 8: Suppress exact normalized-text duplicates
    # --------------------------------------------------

    if deduplicate_text:
        deduped = []
        seen_texts = set()
        for item in ranked_results:
            normalized = " ".join((item.get("text") or "").split()).casefold()
            if normalized and normalized in seen_texts:
                continue
            if normalized:
                seen_texts.add(normalized)
            deduped.append(item)
            if len(deduped) >= limit:
                break
        return deduped

    # --------------------------------------------------
    # STEP 9: Return top results
    # --------------------------------------------------

    return ranked_results[:limit]


def resolve_and_hybrid_search(
    query: str,
    limit: int = 5,
    company: str | None = None,
    periods: list[str] | None = None,
    allowed_document_ids: list[int] | None = None,
) -> dict:
    """
    Hybrid search with optional company and fiscal-period metadata filtering.
    """
    resolved_ids = allowed_document_ids
    resolution_meta = None

    if company and company.strip():
        resolution_meta = resolve_financial_document_ids(
            company_name=company.strip(),
            periods=periods,
        )
        company_doc_ids = resolution_meta.get("document_ids") or []
        if resolution_meta.get("status") != "resolved" or not company_doc_ids:
            return {
                "results": [],
                "allowed_document_ids": [],
                "resolution": resolution_meta,
            }
        if resolved_ids is not None:
            resolved_ids = sorted(set(resolved_ids) & set(company_doc_ids))
        else:
            resolved_ids = company_doc_ids

    results = hybrid_search(
        query=query,
        limit=limit,
        allowed_document_ids=resolved_ids,
    )
    return {
        "results": results,
        "allowed_document_ids": resolved_ids,
        "resolution": resolution_meta,
    }