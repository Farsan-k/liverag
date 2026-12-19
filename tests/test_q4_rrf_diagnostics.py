
from app.crud import search_keyword_chunks
from app.vector_store import search_embeddings

DOCUMENT_ID = 1967

QUERY = "Apple segment operating performance geographic net sales 2026 versus 2025."

CANDIDATE_LIMIT = 50

TARGET_CHUNKS = {
    3335, 3336, 3337, 3338,
    3339, 3340, 3379, 3421,
    4075, 4076,
}

# --------------------------------------------------
# SEMANTIC RETRIEVAL
# --------------------------------------------------

semantic_results = search_embeddings(
    query=QUERY,
    limit=CANDIDATE_LIMIT,
    deduplicate_documents=False,
    allowed_document_ids=[DOCUMENT_ID],
)

semantic_ranks = {}

for rank, result in enumerate(semantic_results, start=1):
    payload = result.payload or {}
    chunk_id = payload.get("chunk_id", result.id)

    semantic_ranks[chunk_id] = rank

# --------------------------------------------------
# KEYWORD RETRIEVAL
# --------------------------------------------------

keyword_results = search_keyword_chunks(
    query=QUERY,
    limit=CANDIDATE_LIMIT,
    allowed_document_ids=[DOCUMENT_ID],
)

keyword_ranks = {
    result["chunk_id"]: rank
    for rank, result in enumerate(keyword_results, start=1)
}

# --------------------------------------------------
# RRF CONTRIBUTION DIAGNOSTICS
# --------------------------------------------------

RRF_K = 60
SEMANTIC_WEIGHT = 2.0
KEYWORD_WEIGHT = 1.0

print("\n" + "=" * 105)
print("Q4 RRF CONTRIBUTION DIAGNOSTICS")
print("=" * 105)

print(
    f"{'Chunk':<10}"
    f"{'Semantic Rank':<17}"
    f"{'Keyword Rank':<16}"
    f"{'Semantic Score':<19}"
    f"{'Keyword Score':<17}"
    f"{'Total RRF':<15}"
)

for chunk_id in sorted(TARGET_CHUNKS):

    semantic_rank = semantic_ranks.get(chunk_id)
    keyword_rank = keyword_ranks.get(chunk_id)

    semantic_score = (
        SEMANTIC_WEIGHT / (RRF_K + semantic_rank)
        if semantic_rank is not None
        else 0.0
    )

    keyword_score = (
        KEYWORD_WEIGHT / (RRF_K + keyword_rank)
        if keyword_rank is not None
        else 0.0
    )

    total_score = semantic_score + keyword_score

    print(
        f"{chunk_id:<10}"
        f"{str(semantic_rank or 'Not found'):<17}"
        f"{str(keyword_rank or 'Not found'):<16}"
        f"{semantic_score:<19.6f}"
        f"{keyword_score:<17.6f}"
        f"{total_score:<15.6f}"
    )

print("\nDiagnostic completed.")
