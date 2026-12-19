
from app.vector_store import hybrid_search

DOCUMENT_ID = 1967

QUERY = "Which geographic regions contributed to Apple's revenue growth?"

results = hybrid_search(
    query=QUERY,
    limit=10,
    allowed_document_ids=[DOCUMENT_ID],
)

print("\nQ4 HYBRID SEARCH RESULTS")
print("=" * 80)

for rank, result in enumerate(results, start=1):
    print(
        f"Rank: {rank} | "
        f"Chunk: {result.get('chunk_id')} | "
        f"RRF Score: {result.get('rrf_score', 0):.6f}"
    )

    print("Text:", result.get("text", "")[:300])
    print("-" * 80)

target_rank = next(
    (
        rank
        for rank, result in enumerate(results, start=1)
        if result.get("chunk_id") == 3335
    ),
    None,
)

print("\nTARGET CHUNK 3335 RANK:", target_rank)
