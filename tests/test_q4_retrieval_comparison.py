from app.crud import search_keyword_chunks
from app.vector_store import hybrid_search

DOCUMENT_ID = 1967

QUERY = "Which geographic regions contributed to Apple's revenue growth?"

print("\n" + "=" * 90)
print("KEYWORD-ONLY RETRIEVAL")
print("=" * 90)

keyword_results = search_keyword_chunks(
    query=QUERY,
    limit=10,
    allowed_document_ids=[DOCUMENT_ID],
)

for rank, result in enumerate(keyword_results, start=1):
    print(
        f"\nRank: {rank}"
        f"\nChunk ID: {result['chunk_id']}"
        f"\nPage: {result['page_number']}"
        f"\nScore: {result['rank']}"
        f"\nText: {result['text'][:500]}"
    )


print("\n" + "=" * 90)
print("HYBRID RETRIEVAL")
print("=" * 90)

hybrid_results = hybrid_search(
    query=QUERY,
    limit=10,
    allowed_document_ids=[DOCUMENT_ID],
)

for rank, result in enumerate(hybrid_results, start=1):
    print(
        f"\nRank: {rank}"
        f"\nChunk ID: {result['chunk_id']}"
        f"\nPage: {result['page_number']}"
        f"\nRRF Score: {result['rrf_score']:.6f}"
        f"\nText: {result['text'][:500]}"
    )