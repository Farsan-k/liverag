
from app.vector_store import hybrid_search


# ============================================================
# CONFIGURATION
# ============================================================

DOCUMENT_ID = 1967
TOP_K = 10

QUERIES = [
    "What factors drove Apple's revenue growth in FY2026?",
    "How did Apple's iPhone revenue perform in FY2026?",
    "How did Apple's Services revenue grow in FY2026?",
    "Which geographic regions contributed to Apple's revenue growth?",
    "How did Apple's product revenue compare with Services revenue in FY2026?",
]

# Expected evidence chunks for focused retrieval checks.
EXPECTED_CHUNKS = {
    1: [3340, 3339, 3341],
    2: [3340, 3419],
    3: [3341, 3340, 3420],
    4: [3335, 3512],
    5: [3379, 3339, 3340],
}


# ============================================================
# RETRIEVAL EVALUATION
# ============================================================

def run_retrieval_evaluation():

    print("\n" + "=" * 110)
    print("FINOVA AI - MULTI-QUESTION RETRIEVAL EVALUATION")
    print("=" * 110)

    overall_document_filter = True
    question_results = {}

    for question_number, query in enumerate(QUERIES, start=1):

        print("\n")
        print("#" * 110)
        print(f"QUESTION {question_number}: {query}")
        print("#" * 110)

        try:
            results = hybrid_search(
                query=query,
                limit=TOP_K,
                allowed_document_ids=[DOCUMENT_ID],
            )

            if not results:
                print("\nNo results found.")
                question_results[question_number] = []
                continue

            retrieved_chunk_ids = []

            print(f"\nTotal results retrieved: {len(results)}")

            for rank, result in enumerate(results, start=1):

                chunk_id = result.get("chunk_id")
                document_id = result.get("document_id")
                rrf_score = result.get("rrf_score", 0)
                text = result.get("text", "")

                retrieved_chunk_ids.append(chunk_id)

                # Verify document filtering.
                if document_id != DOCUMENT_ID:
                    overall_document_filter = False

                print("\n" + "-" * 110)
                print(
                    f"Rank: {rank} | "
                    f"Chunk ID: {chunk_id} | "
                    f"Document ID: {document_id} | "
                    f"RRF Score: {rrf_score:.6f}"
                )

                print("\nText:")
                print(text[:500])

            question_results[question_number] = retrieved_chunk_ids

            # ------------------------------------------------
            # Expected evidence check
            # ------------------------------------------------

            expected = EXPECTED_CHUNKS.get(question_number, [])

            found_expected = [
                chunk_id
                for chunk_id in expected
                if chunk_id in retrieved_chunk_ids
            ]

            missing_expected = [
                chunk_id
                for chunk_id in expected
                if chunk_id not in retrieved_chunk_ids
            ]

            print("\n" + "=" * 110)
            print(f"QUESTION {question_number} SUMMARY")
            print("=" * 110)

            print("Retrieved chunk IDs:", retrieved_chunk_ids)
            print("Expected evidence chunks:", expected)
            print("Expected chunks found:", found_expected)
            print("Expected chunks missing:", missing_expected)

            # ------------------------------------------------
            # Geographic question special evaluation
            # ------------------------------------------------

            if question_number == 4:

                target_chunk = 3335

                target_rank = next(
                    (
                        rank
                        for rank, chunk_id
                        in enumerate(retrieved_chunk_ids, start=1)
                        if chunk_id == target_chunk
                    ),
                    None,
                )

                print("\nGEOGRAPHIC RETRIEVAL CHECK")
                print("Target Chunk ID:", target_chunk)
                print("Target Rank:", target_rank)
                print("Target Found:", target_rank is not None)

        except Exception as error:

            print(f"\nERROR during Question {question_number}: {error}")
            question_results[question_number] = []

    # ========================================================
    # FINAL SUMMARY
    # ========================================================

    print("\n\n" + "=" * 110)
    print("FINAL MULTI-QUESTION RETRIEVAL SUMMARY")
    print("=" * 110)

    print("\nDocument Filter:", overall_document_filter)

    for question_number, chunk_ids in question_results.items():

        expected = EXPECTED_CHUNKS.get(question_number, [])

        found = [
            chunk_id
            for chunk_id in expected
            if chunk_id in chunk_ids
        ]

        print(f"\nQ{question_number}: {QUERIES[question_number - 1]}")
        print("Retrieved:", chunk_ids)
        print(f"Expected evidence found: {len(found)}/{len(expected)}")

        if question_number == 4:
            target_rank = next(
                (
                    rank
                    for rank, chunk_id in enumerate(chunk_ids, start=1)
                    if chunk_id == 3335
                ),
                None,
            )
            print("Geographic chunk 3335 rank:", target_rank)

    print("\n" + "=" * 110)
    print("MULTI-QUESTION RETRIEVAL EVALUATION COMPLETED")
    print("=" * 110)


# ============================================================
# ENTRY POINT
# ============================================================

if __name__ == "__main__":
    run_retrieval_evaluation()
