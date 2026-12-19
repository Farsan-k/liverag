
from app.crud import search_keyword_chunks

DOCUMENT_ID = 1967
TARGET_CHUNK_ID = 3335

TEST_QUERIES = [
    "geographic segment net sales change",
    "regional segment net sales",
    "geographic segment sales growth",
    "reportable segments net sales",
]

for query in TEST_QUERIES:

    print("\n" + "=" * 80)
    print("QUERY:", query)
    print("=" * 80)

    results = search_keyword_chunks(
        query=query,
        limit=50,
        allowed_document_ids=[DOCUMENT_ID],
    )

    target = next(
        (
            (rank, result)
            for rank, result in enumerate(results, start=1)
            if result["chunk_id"] == TARGET_CHUNK_ID
        ),
        None,
    )

    if target:
        rank, result = target
        print("Chunk 3335 FOUND")
        print("Rank:", rank)
        print("Score:", result["rank"])
    else:
        print("Chunk 3335 NOT FOUND in top 50")
