from app.crud import search_keyword_chunks

DOCUMENT_ID = 1967

QUERIES = [
    "What factors drove Apple's revenue growth in FY2026?",
    "How did Apple's iPhone revenue perform in FY2026?",
    "How did Apple's Services revenue grow in FY2026?",
    "Which geographic regions contributed to Apple's revenue growth?",
    "How did Apple's product revenue compare with Services revenue in FY2026?",
]

for index, query in enumerate(QUERIES, start=1):

    print("\n" + "=" * 90)
    print(f"QUESTION {index}: {query}")
    print("=" * 90)

    results = search_keyword_chunks(
        query=query,
        limit=10,
        allowed_document_ids=[DOCUMENT_ID],
    )

    print(f"\nRetrieved chunks: {len(results)}")

    for rank, result in enumerate(results, start=1):

        print("-" * 80)
        print(f"Rank: {rank}")
        print(f"Chunk ID: {result['chunk_id']}")
        print(f"Page: {result['page_number']}")
        print(f"Keyword score: {result['rank']}")
        print(f"Text: {result['text'][:700]}")