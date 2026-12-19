"""Evaluate semantic, keyword, hybrid RRF, and hybrid+rerank retrieval on the benchmark dataset."""

import json
import sys
import time
from pathlib import Path
from typing import Any

# Ensure repo root is importable when executed as a script.
REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from app.crud import search_keyword_chunks  # noqa: E402
from app.vector_store import hybrid_search, search_embeddings  # noqa: E402


BENCHMARK_PATH = REPO_ROOT / "data" / "retrieval_benchmark.json"


def _load_benchmark(path: Path = BENCHMARK_PATH) -> list[dict[str, Any]]:
    data = json.loads(path.read_text(encoding="utf-8"))
    return data["cases"]


def _evaluate_method(
    name: str,
    retriever_fn,
    cases: list[dict[str, Any]],
    top_k: int = 10,
) -> dict[str, Any]:
    hits_at_5 = 0
    hits_at_10 = 0
    recalls_at_5 = []
    recalls_at_10 = []
    precisions_at_5 = []
    mrrs = []
    duplicate_rates = []
    doc_filter_ok_count = 0
    latencies_ms = []
    per_case = []

    for case in cases:
        query = case["question"]
        allowed_ids = case.get("allowed_document_ids")
        expected_ids = set(case["expected_chunk_ids"])

        t0 = time.perf_counter()
        results = retriever_fn(query=query, limit=top_k, allowed_document_ids=allowed_ids)
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        latencies_ms.append(elapsed_ms)

        retrieved_ids = [item["chunk_id"] for item in results]
        retrieved_doc_ids = [item["document_id"] for item in results]

        top5_ids = retrieved_ids[:5]
        top10_ids = retrieved_ids[:10]

        found_5 = expected_ids.intersection(top5_ids)
        found_10 = expected_ids.intersection(top10_ids)

        hit_5 = int(bool(found_5))
        hit_10 = int(bool(found_10))
        hits_at_5 += hit_5
        hits_at_10 += hit_10

        recalls_at_5.append(len(found_5) / len(expected_ids))
        recalls_at_10.append(len(found_10) / len(expected_ids))
        precisions_at_5.append(len(found_5) / max(len(top5_ids), 1))

        rr = 0.0
        for rank, cid in enumerate(top10_ids, start=1):
            if cid in expected_ids:
                rr = 1.0 / rank
                break
        mrrs.append(rr)

        unique_count = len(set(retrieved_ids))
        dup_rate = (
            (len(retrieved_ids) - unique_count) / len(retrieved_ids)
            if retrieved_ids
            else 0.0
        )
        duplicate_rates.append(dup_rate)

        if allowed_ids:
            filter_ok = all(did in allowed_ids for did in retrieved_doc_ids)
        else:
            filter_ok = True
        if filter_ok:
            doc_filter_ok_count += 1

        per_case.append(
            {
                "id": case["id"],
                "category": case["category"],
                "hit@5": hit_5,
                "hit@10": hit_10,
                "rr": round(rr, 4),
                "top5": top5_ids,
                "expected": list(case["expected_chunk_ids"]),
                "doc_filter_ok": filter_ok,
                "latency_ms": round(elapsed_ms, 1),
            }
        )

    n = len(cases)
    return {
        "method": name,
        "cases": n,
        "hit@5": round(hits_at_5 / n, 4),
        "hit@10": round(hits_at_10 / n, 4),
        "recall@5": round(sum(recalls_at_5) / n, 4),
        "recall@10": round(sum(recalls_at_10) / n, 4),
        "precision@5": round(sum(precisions_at_5) / n, 4),
        "mrr@10": round(sum(mrrs) / n, 4),
        "duplicate_rate": round(sum(duplicate_rates) / n, 4),
        "doc_filter_accuracy": round(doc_filter_ok_count / n, 4),
        "avg_latency_ms": round(sum(latencies_ms) / n, 1),
        "per_case": per_case,
    }


def _semantic_retriever(query: str, limit: int, allowed_document_ids):
    points = search_embeddings(
        query=query,
        limit=limit,
        deduplicate_documents=False,
        allowed_document_ids=allowed_document_ids,
    )
    out = []
    for p in points:
        payload = p.payload or {}
        out.append(
            {
                "chunk_id": payload.get("chunk_id", p.id),
                "document_id": payload.get("document_id"),
                "text": payload.get("text", ""),
                "score": p.score,
            }
        )
    return out


def _keyword_retriever(query: str, limit: int, allowed_document_ids):
    return search_keyword_chunks(
        query=query,
        limit=limit,
        allowed_document_ids=allowed_document_ids,
    )


def _hybrid_rrf_only_retriever(query: str, limit: int, allowed_document_ids):
    # Measure pure Weighted RRF ordering without reranking adjustments.
    results = hybrid_search(
        query=query,
        limit=max(limit * 2, 20),
        allowed_document_ids=allowed_document_ids,
    )
    results.sort(
        key=lambda item: (
            -(item.get("rrf_score") or 0.0),
            item.get("semantic_rank") if item.get("semantic_rank") is not None else float("inf"),
            item["chunk_id"],
        )
    )
    return results[:limit]


def _hybrid_rerank_retriever(query: str, limit: int, allowed_document_ids):
    return hybrid_search(
        query=query,
        limit=limit,
        allowed_document_ids=allowed_document_ids,
    )


def run_benchmark(top_k: int = 10) -> dict[str, Any]:
    cases = _load_benchmark()

    # Warm embedding model outside timing measurements.
    from app.embeddings import generate_embedding
    generate_embedding("warmup")

    summaries = [
        _evaluate_method("semantic_only", _semantic_retriever, cases, top_k=top_k),
        _evaluate_method("keyword_only", _keyword_retriever, cases, top_k=top_k),
        _evaluate_method("hybrid_rrf_no_rerank", _hybrid_rrf_only_retriever, cases, top_k=top_k),
        _evaluate_method("hybrid_with_rerank", _hybrid_rerank_retriever, cases, top_k=top_k),
    ]

    return {
        "top_k": top_k,
        "summaries": [
            {k: v for k, v in s.items() if k != "per_case"}
            for s in summaries
        ],
        "details": summaries,
    }


if __name__ == "__main__":
    report = run_benchmark(top_k=10)
    print("\n=== RETRIEVAL BENCHMARK SUMMARY ===")
    for row in report["summaries"]:
        print(json.dumps(row))
    print("\n=== PER-CASE MISSES (hybrid_with_rerank hit@5 == 0) ===")
    for s in report["details"]:
        if s["method"] == "hybrid_with_rerank":
            for c in s["per_case"]:
                if c["hit@5"] == 0 or c["rr"] < 0.5:
                    print(json.dumps(c))
