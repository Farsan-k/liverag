
from app.vector_store import search_embeddings

DOCUMENT_ID = 1967

QUERY = "Which geographic regions contributed to Apple's revenue growth?"

TARGET_CHUNKS = {
    3335, 3336, 3337, 3338, 3339,
    3340, 3379, 3421, 4075, 4076,
}

results = search_embeddings(
    query=QUERY,
    limit=50,
    deduplicate_documents=False,
    allowed_document_ids=[DOCUMENT_ID],
)

print("\nQ4 SEMANTIC RETRIEVAL ANALYSIS")
print("=" * 90)

for rank, result in enumerate(results, start=1):
    payload = result.payload or {}
    chunk_id = payload.get("chunk_id", result.id)

    if chunk_id in TARGET_CHUNKS:
        print(
            f"Rank: {rank:<4} "
            f"Chunk: {chunk_id:<6} "
            f"Score: {result.score:.4f}"
        )

print("\nSemantic diagnostic completed.")
