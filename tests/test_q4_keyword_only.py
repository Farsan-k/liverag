from app.crud import search_keyword_chunks

results = search_keyword_chunks(
    query="Which geographic regions contributed to Apple's revenue growth?",
    limit=10,
    allowed_document_ids=[1967],
)

for rank, result in enumerate(results, start=1):
    print(f"\nRank: {rank}")
    print(f"Chunk ID: {result['chunk_id']}")
    print(f"Page: {result['page_number']}")
    print(f"Score: {result['rank']}")
    print(f"Text: {result['text'][:600]}")