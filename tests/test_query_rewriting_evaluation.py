
from app.vector_store import hybrid_search


# ============================================================
# CONFIGURATION
# ============================================================

DOCUMENT_ID = 1967
TOP_K = 10

# Original questions asked by the user
QUERIES = [
    {
        "name": "Q1 - Revenue Growth",
        "original": "What factors drove Apple's revenue growth in FY2026?",
        "rewritten": (
            "Apple FY2026 revenue growth drivers iPhone Mac "
            "Services advertising cloud net sales 2026 versus 2025."
        ),
        "expected_chunks": [3340, 3339, 3341],
    },
    {
        "name": "Q2 - iPhone Revenue",
        "original": "How did Apple's iPhone revenue perform in FY2026?",
        "rewritten": (
            "Apple iPhone net sales FY2026 compared with FY2025 "
            "revenue growth higher sales Pro models."
        ),
        "expected_chunks": [3340, 3419],
    },
    {
        "name": "Q3 - Services Revenue",
        "original": "How did Apple's Services revenue grow in FY2026?",
        "rewritten": (
            "Apple Services net sales FY2026 compared with FY2025 "
            "advertising cloud services revenue growth."
        ),
        "expected_chunks": [3341, 3340, 3420],
    },
    {
        "name": "Q4 - Geographic Revenue",
        "original": "Which geographic regions contributed to Apple's revenue growth?",
        "rewritten": (
            "Apple segment operating performance geographic "
            "net sales 2026 versus 2025."
        ),
        "expected_chunks": [3335, 3512],
    },
    {
        "name": "Q5 - Products vs Services",
        "original": (
            "How did Apple's product revenue compare with "
            "Services revenue in FY2026?"
        ),
        "rewritten": (
            "Apple Products net sales versus Services net sales "
            "FY2026 compared with FY2025 revenue growth."
        ),
        "expected_chunks": [3379, 3339, 3340],
    },
]


# ============================================================
# RETRIEVAL FUNCTION
# ============================================================

def retrieve_chunks(query):

    results = hybrid_search(
        query=query,
        limit=TOP_K,
        allowed_document_ids=[DOCUMENT_ID],
    )

    chunk_ids = [
        result.get("chunk_id")
        for result in results
    ]

    return results, chunk_ids


# ============================================================
# EVALUATION FUNCTION
# ============================================================

def evaluate_query(query, expected_chunks):

    results, retrieved_ids = retrieve_chunks(query)

    found = [
        chunk_id
        for chunk_id in expected_chunks
        if chunk_id in retrieved_ids
    ]

    missing = [
        chunk_id
        for chunk_id in expected_chunks
        if chunk_id not in retrieved_ids
    ]

    ranks = {}

    for chunk_id in expected_chunks:
        ranks[chunk_id] = (
            retrieved_ids.index(chunk_id) + 1
            if chunk_id in retrieved_ids
            else None
        )

    return {
        "results": results,
        "retrieved_ids": retrieved_ids,
        "found": found,
        "missing": missing,
        "ranks": ranks,
        "evidence_found": len(found),
        "evidence_total": len(expected_chunks),
    }


# ============================================================
# DISPLAY RESULTS
# ============================================================

def print_results(label, evaluation):

    print("\n" + "-" * 100)
    print(label)
    print("-" * 100)

    print("Retrieved chunk IDs:")
    print(evaluation["retrieved_ids"])

    print(
        "Expected evidence found:",
        f'{evaluation["evidence_found"]}/'
        f'{evaluation["evidence_total"]}'
    )

    print("Expected chunks found:", evaluation["found"])
    print("Expected chunks missing:", evaluation["missing"])

    print("\nExpected chunk rankings:")

    for chunk_id, rank in evaluation["ranks"].items():
        print(f"Chunk {chunk_id}: Rank {rank}")

    print("\nTop 10 retrieved chunks:")

    for rank, result in enumerate(
        evaluation["results"],
        start=1
    ):

        print(
            f"Rank {rank} | "
            f"Chunk ID: {result.get('chunk_id')} | "
            f"RRF Score: {result.get('rrf_score', 0):.6f}"
        )

        print(result.get("text", "")[:250])
        print()


# ============================================================
# MAIN EVALUATION
# ============================================================

def run_query_rewriting_evaluation():

    print("\n" + "=" * 110)
    print("FINOVA AI - QUERY REWRITING EVALUATION")
    print("=" * 110)

    overall_results = []

    for question in QUERIES:

        name = question["name"]
        original_query = question["original"]
        rewritten_query = question["rewritten"]
        expected_chunks = question["expected_chunks"]

        print("\n\n" + "#" * 110)
        print(name)
        print("#" * 110)

        print("\nOriginal query:")
        print(original_query)

        print("\nRewritten query:")
        print(rewritten_query)

        try:

            original_evaluation = evaluate_query(
                original_query,
                expected_chunks,
            )

            rewritten_evaluation = evaluate_query(
                rewritten_query,
                expected_chunks,
            )

            print_results(
                "ORIGINAL QUERY RESULTS",
                original_evaluation,
            )

            print_results(
                "REWRITTEN QUERY RESULTS",
                rewritten_evaluation,
            )

            improvement = (
                rewritten_evaluation["evidence_found"]
                - original_evaluation["evidence_found"]
            )

            print("\n" + "=" * 100)
            print("QUERY COMPARISON")
            print("=" * 100)

            print(
                "Original evidence:",
                f'{original_evaluation["evidence_found"]}/'
                f'{original_evaluation["evidence_total"]}'
            )

            print(
                "Rewritten evidence:",
                f'{rewritten_evaluation["evidence_found"]}/'
                f'{rewritten_evaluation["evidence_total"]}'
            )

            print("Evidence difference:", improvement)

            overall_results.append({
                "name": name,
                "original": original_evaluation,
                "rewritten": rewritten_evaluation,
            })

        except Exception as error:

            print("\nERROR:", error)

    # ========================================================
    # FINAL COMPARISON
    # ========================================================

    print("\n\n" + "=" * 110)
    print("FINAL QUERY REWRITING COMPARISON")
    print("=" * 110)

    original_total = 0
    rewritten_total = 0
    expected_total = 0

    for item in overall_results:

        original = item["original"]
        rewritten = item["rewritten"]

        original_total += original["evidence_found"]
        rewritten_total += rewritten["evidence_found"]
        expected_total += original["evidence_total"]

        print("\n", item["name"])

        print(
            f'Original: {original["evidence_found"]}/'
            f'{original["evidence_total"]}'
        )

        print(
            f'Rewritten: {rewritten["evidence_found"]}/'
            f'{rewritten["evidence_total"]}'
        )

    print("\n" + "-" * 100)

    print(
        f"Original total evidence: "
        f"{original_total}/{expected_total}"
    )

    print(
        f"Rewritten total evidence: "
        f"{rewritten_total}/{expected_total}"
    )

    print(
        "Evidence difference:",
        rewritten_total - original_total
    )

    print("\n" + "=" * 110)
    print("QUERY REWRITING EVALUATION COMPLETED")
    print("=" * 110)


# ============================================================
# ENTRY POINT
# ============================================================

if __name__ == "__main__":
    run_query_rewriting_evaluation()
