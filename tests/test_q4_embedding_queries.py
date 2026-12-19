
from app.vector_store import search_embeddings

DOCUMENT_ID = 1967

QUERIES = [
    "Which geographic regions contributed to Apple's revenue growth?",
    "What was Apple's net sales growth by reportable geographic segment in 2026?",
    "Compare Apple's 2026 revenue across Americas, Europe, Greater China and Japan.",
    "Apple segment operating performance geographic net sales 2026 versus 2025.",
]

TARGET_CHUNK_ID = 3335

for query in QUERIES:
    print("\n" + "=" * 90)
    print("QUERY:", query)

    results = search_embeddings(
        query=query,
        limit=50,
        deduplicate_documents=False,
        allowed_document_ids=[DOCUMENT_ID],
    )

    target = next(
        (
            (rank, result.score)
            for rank, result in enumerate(results, start=1)
            if (result.payload or {}).get("chunk_id") == TARGET_CHUNK_ID
        ),
        None,
    )

    if target:
        print(f"Chunk 3335 rank: {target[0]}")
        print("QUERY:", query)
        print(f"Similarity score: {target[1]:.4f}")
    else:
        print("Chunk 3335 not found in top 50")
