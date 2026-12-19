
from app.crud import search_keyword_chunks, get_chunk_metadata

DOCUMENT_ID = 1967
TARGET_CHUNK_ID = 3335

QUERY = "Which geographic regions contributed to Apple's revenue growth?"

print("\n" + "=" * 80)
print("TARGET CHUNK 3335")
print("=" * 80)

metadata = get_chunk_metadata([TARGET_CHUNK_ID])

print(metadata)

print("\n" + "=" * 80)
print("KEYWORD SEARCH - TOP 50")
print("=" * 80)

results = search_keyword_chunks(
    query=QUERY,
    limit=50,
    allowed_document_ids=[DOCUMENT_ID],
)

for rank, result in enumerate(results, start=1):
    if result["chunk_id"] == TARGET_CHUNK_ID:
        print("\nTARGET CHUNK FOUND!")
        print("Rank:", rank)
        print("Score:", result["rank"])
        print("Text:", result["text"])
        break
else:
    print("\nChunk 3335 was NOT found in the keyword top 50.")
