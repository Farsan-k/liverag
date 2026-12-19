
import io
from contextlib import redirect_stdout, redirect_stderr

from app.graph.nodes import research_node, retrieve_node

QUESTION = (
    "How did Apple's free cash flow change in FY2026 compared with "
    "FY2025, calculated as operating cash flow minus capital expenditures?"
)


def run_test():
    print("=" * 65)
    print("SINGLE QUESTION RETRIEVAL TEST - QUESTION 20")
    print("=" * 65)

    state = {"question": QUESTION, "limit": 10}

    print("\nQUESTION:")
    print(QUESTION)

    with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
        research_result = research_node(state)

    if research_result.get("error"):
        print("\nResearch error:", research_result["error"])
        return

    state.update(research_result)

    plan = state.get("research_plan", {})

    print("\nGENERATED RETRIEVAL QUERIES:")
    for query in plan.get("retrieval_queries", []):
        print("-", query)

    with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
        retrieval_result = retrieve_node(state)

    if retrieval_result.get("error"):
        print("\nRetrieval error:", retrieval_result["error"])
        return

    chunks = retrieval_result.get("retrieved_chunks", [])

    print("\n" + "=" * 65)
    print("RETRIEVED CHUNK CONTENTS")
    print("=" * 65)

    for chunk in chunks:
        print("\n" + "-" * 60)
        print("CHUNK ID:", chunk.get("chunk_id"))
        print("DOCUMENT ID:", chunk.get("document_id"))

        chunk_text = next(
            (
                chunk.get(key)
                for key in ("text", "chunk_text", "content", "page_content")
                if isinstance(chunk.get(key), str)
            ),
            ""
        )

        if chunk_text:
            print("TEXT:")
            print(chunk_text[:1200])
        else:
            print("Text field not found:", list(chunk.keys()))

    print("\n" + "=" * 65)
    print("RETRIEVAL SUMMARY")
    print("=" * 65)
    print("Total chunks:", len(chunks))
    print("Retrieved chunk IDs:", [
        chunk.get("chunk_id") for chunk in chunks
    ])
    print("Context length:", len(retrieval_result.get("context", "")))
    print("Source count:", len(retrieval_result.get("sources", [])))

    print("\nTEST COMPLETED")


if __name__ == "__main__":
    run_test()
