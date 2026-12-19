
from app.graph.nodes import research_node, retrieve_node


QUESTIONS = [
    "What factors drove Apple's revenue growth in FY2026?",
    "How did Apple's iPhone revenue perform in FY2026?",
    "How did Apple's Services revenue grow in FY2026?",
    "Which geographic regions contributed to Apple's revenue growth?",
    "How did Apple's product revenue compare with Services revenue in FY2026?",
]

EXPECTED_CHUNKS = {
    1: [3340, 3339, 3341],
    2: [3340, 3419],
    3: [3341, 3340, 3420],
    4: [3335, 3512],
    5: [3379, 3339, 3340],
}


def run_test():

    print("\n" + "=" * 100)
    print("FINOVA AI - ACTUAL LANGGRAPH NODE RETRIEVAL TEST")
    print("=" * 100)

    total_found = 0
    total_expected = 0

    for index, question in enumerate(QUESTIONS, start=1):

        print("\n" + "#" * 100)
        print(f"QUESTION {index}: {question}")
        print("#" * 100)

        state = {
            "question": question,
            "limit": 10,
        }

        try:

            # Execute the actual research node.
            research_result = research_node(state)

            if research_result.get("error"):
                print("RESEARCH ERROR:", research_result["error"])
                continue

            state.update(research_result)

            plan = state.get("research_plan", {})

            print("\nGenerated retrieval queries:")

            for query in plan.get("retrieval_queries", []):
                print("-", query)

            print("\nExecuting actual retrieve_node()...")

            # Execute the actual retrieval node.
            retrieval_result = retrieve_node(state)

            if retrieval_result.get("error"):
                print("RETRIEVAL ERROR:", retrieval_result["error"])
                continue

            retrieved_chunks = retrieval_result.get(
                "retrieved_chunks", []
            )

            retrieved_ids = [
                chunk.get("chunk_id")
                for chunk in retrieved_chunks
            ]

            expected = EXPECTED_CHUNKS[index]

            found = [
                chunk_id
                for chunk_id in expected
                if chunk_id in retrieved_ids
            ]

            missing = [
                chunk_id
                for chunk_id in expected
                if chunk_id not in retrieved_ids
            ]

            total_found += len(found)
            total_expected += len(expected)

            print("\nResolved retrieved document IDs:")

            print(sorted({
                chunk.get("document_id")
                for chunk in retrieved_chunks
                if chunk.get("document_id") is not None
            }))

            print("\nRetrieved chunk IDs:")
            print(retrieved_ids)

            print("\nExpected evidence:")
            print(f"{len(found)}/{len(expected)}")

            print("Found:", found)
            print("Missing:", missing)

            print("\nContext length:")
            print(len(retrieval_result.get("context", "")))

            print("\nSource count:")
            print(len(retrieval_result.get("sources", [])))

        except Exception as exc:
            print("\nTEST ERROR:", repr(exc))

    print("\n" + "=" * 100)
    print("FINAL ACTUAL NODE RETRIEVAL RESULTS")
    print("=" * 100)

    print(f"Evidence recovered: {total_found}/{total_expected}")

    print("Evaluation completed.")


if __name__ == "__main__":
    run_test()
