
from app.vector_store import hybrid_search
from app.agents.research_agent import (
    create_research_plan,
    generate_retrieval_queries,
)


# ============================================================
# CONFIGURATION
# ============================================================

DOCUMENT_ID = 1967
TOP_K = 10
PER_QUERY_LIMIT = 20

QUERIES = [
    {
        "name": "Q1 - Revenue Growth",
        "original": "What factors drove Apple's revenue growth in FY2026?",
        "manual": (
            "Apple FY2026 revenue growth drivers iPhone Mac "
            "Services advertising cloud net sales 2026 versus 2025."
        ),
        "expected_chunks": [3340, 3339, 3341],
    },
    {
        "name": "Q2 - iPhone Revenue",
        "original": "How did Apple's iPhone revenue perform in FY2026?",
        "manual": (
            "Apple iPhone net sales FY2026 compared with FY2025 "
            "revenue growth higher sales Pro models."
        ),
        "expected_chunks": [3340, 3419],
    },
    {
        "name": "Q3 - Services Revenue",
        "original": "How did Apple's Services revenue grow in FY2026?",
        "manual": (
            "Apple Services net sales FY2026 compared with FY2025 "
            "advertising cloud services revenue growth."
        ),
        "expected_chunks": [3341, 3340, 3420],
    },
    {
        "name": "Q4 - Geographic Revenue",
        "original": "Which geographic regions contributed to Apple's revenue growth?",
        "manual": (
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
        "manual": (
            "Apple Products net sales versus Services net sales "
            "FY2026 compared with FY2025 revenue growth."
        ),
        "expected_chunks": [3379, 3339, 3340],
    },
]


# ============================================================
# SINGLE QUERY RETRIEVAL
# ============================================================

def retrieve_chunks(query, limit=TOP_K):

    return hybrid_search(
        query=query,
        limit=limit,
        allowed_document_ids=[DOCUMENT_ID],
    )


# ============================================================
# MULTI-QUERY RRF AGGREGATION
# ============================================================

def retrieve_generated_queries(generated_queries):

    combined = {}

    for query_index, query in enumerate(generated_queries, start=1):

        results = retrieve_chunks(
            query,
            limit=PER_QUERY_LIMIT,
        )

        print(f"\nRetrieval query {query_index}: {query}")
        print("Retrieved candidates:", len(results))

        for result in results:

            chunk_id = result.get("chunk_id")

            if chunk_id is None:
                continue

            score = float(result.get("rrf_score", 0))

            if chunk_id not in combined:

                combined[chunk_id] = {
                    **result,
                    "rrf_score": score,
                    "query_match_count": 1,
                    "best_semantic_rank": result.get("semantic_rank"),
                    "best_keyword_rank": result.get("keyword_rank"),
                }

            else:

                item = combined[chunk_id]

                item["rrf_score"] += score
                item["query_match_count"] += 1

                semantic_rank = result.get("semantic_rank")
                keyword_rank = result.get("keyword_rank")

                current_semantic = item["best_semantic_rank"]
                current_keyword = item["best_keyword_rank"]

                if semantic_rank is not None:
                    if current_semantic is None:
                        item["best_semantic_rank"] = semantic_rank
                    else:
                        item["best_semantic_rank"] = min(
                            current_semantic,
                            semantic_rank,
                        )

                if keyword_rank is not None:
                    if current_keyword is None:
                        item["best_keyword_rank"] = keyword_rank
                    else:
                        item["best_keyword_rank"] = min(
                            current_keyword,
                            keyword_rank,
                        )

    ranked_results = sorted(
        combined.values(),
        key=lambda item: (
            -item["rrf_score"],
            (
                item["best_semantic_rank"]
                if item["best_semantic_rank"] is not None
                else float("inf")
            ),
            item["chunk_id"],
        ),
    )

    return ranked_results[:TOP_K]


# ============================================================
# EVALUATION
# ============================================================

def evaluate_results(results, expected_chunks):

    retrieved_ids = [
        result.get("chunk_id")
        for result in results
    ]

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

    ranks = {
        chunk_id: (
            retrieved_ids.index(chunk_id) + 1
            if chunk_id in retrieved_ids
            else None
        )
        for chunk_id in expected_chunks
    }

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
# DISPLAY
# ============================================================

def print_evaluation(label, evaluation):

    print("\n" + "-" * 90)
    print(label)
    print("-" * 90)

    print("Retrieved IDs:", evaluation["retrieved_ids"])

    print(
        "Evidence:",
        f'{evaluation["evidence_found"]}/'
        f'{evaluation["evidence_total"]}',
    )

    print("Found:", evaluation["found"])
    print("Missing:", evaluation["missing"])

    print("Expected chunk ranks:", evaluation["ranks"])


# ============================================================
# MAIN
# ============================================================

def run_evaluation():

    print("\n" + "=" * 100)
    print("FINOVA AI - LLM QUERY REWRITING EVALUATION")
    print("=" * 100)

    totals = {
        "original": 0,
        "manual": 0,
        "llm": 0,
        "expected": 0,
    }

    for question in QUERIES:

        print("\n\n" + "#" * 100)
        print(question["name"])
        print("#" * 100)

        original_query = question["original"]
        manual_query = question["manual"]
        expected_chunks = question["expected_chunks"]

        try:

            # Generate the structured research plan.
            plan = create_research_plan(original_query)

            # Generate LLM retrieval queries.
            generated_queries = generate_retrieval_queries(
                question=original_query,
                plan=plan,
            )

            print("\nGenerated LLM queries:")

            for index, query in enumerate(
                generated_queries,
                start=1,
            ):
                print(f"{index}. {query}")

            if not generated_queries:
                print("WARNING: No LLM queries generated.")

            # Original query retrieval.
            original_results = retrieve_chunks(original_query)

            # Manual query retrieval.
            manual_results = retrieve_chunks(manual_query)

            # Combined LLM query retrieval.
            llm_results = (
                retrieve_generated_queries(generated_queries)
                if generated_queries
                else []
            )

            # Evaluate all three approaches.
            original_eval = evaluate_results(
                original_results,
                expected_chunks,
            )

            manual_eval = evaluate_results(
                manual_results,
                expected_chunks,
            )

            llm_eval = evaluate_results(
                llm_results,
                expected_chunks,
            )

            print_evaluation("ORIGINAL QUERY", original_eval)
            print_evaluation("MANUAL REWRITING", manual_eval)
            print_evaluation("LLM GENERATED REWRITING", llm_eval)

            print("\n" + "=" * 90)
            print("QUESTION COMPARISON")
            print("=" * 90)

            print(
                f'Original: {original_eval["evidence_found"]}/'
                f'{original_eval["evidence_total"]}'
            )

            print(
                f'Manual:   {manual_eval["evidence_found"]}/'
                f'{manual_eval["evidence_total"]}'
            )

            print(
                f'LLM:      {llm_eval["evidence_found"]}/'
                f'{llm_eval["evidence_total"]}'
            )

            totals["original"] += original_eval["evidence_found"]
            totals["manual"] += manual_eval["evidence_found"]
            totals["llm"] += llm_eval["evidence_found"]
            totals["expected"] += len(expected_chunks)

        except Exception as exc:

            print("\nERROR:", repr(exc))

    # ========================================================
    # FINAL SUMMARY
    # ========================================================

    print("\n\n" + "=" * 100)
    print("FINAL BENCHMARK SUMMARY")
    print("=" * 100)

    print(
        f'Original: {totals["original"]}/{totals["expected"]}'
    )

    print(
        f'Manual:   {totals["manual"]}/{totals["expected"]}'
    )

    print(
        f'LLM:      {totals["llm"]}/{totals["expected"]}'
    )

    print(
        "LLM improvement over original:",
        totals["llm"] - totals["original"],
    )

    print(
        "LLM difference from manual:",
        totals["llm"] - totals["manual"],
    )

    print("\nEVALUATION COMPLETED")


if __name__ == "__main__":
    run_evaluation()
