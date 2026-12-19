"""Agent 2: Retrieval Agent for hybrid narrative and structured financial evidence retrieval."""

from __future__ import annotations

from collections import defaultdict
import re
from typing import Any, Callable

from app.analysis.query_service import retrieve_structured_evidence
from app.crud import resolve_financial_document_ids
from app.vector_store import hybrid_search


_BOILERPLATE_MARKERS = (
    "table of contents",
    "exhibit 21.1",
    "jurisdiction of incorporation",
    "pursuant to section 13 or 15(d)",
    "forward-looking statements",
)


def build_search_queries(
    question: str,
    research_plan: dict[str, Any] | None = None,
    *,
    broadened: bool = False,
) -> list[str]:
    """Build deduplicated multi-query search queries from the question and plan."""
    plan = research_plan or {}
    search_queries: list[str] = [question]

    company = plan.get("company")
    companies = plan.get("companies") or ([company] if company else [])
    metrics = plan.get("metrics") or []
    periods = plan.get("periods") or []

    company_text = str(company).strip() if company else ""
    period_text = " ".join(
        str(p).strip() for p in periods if str(p).strip()
    )

    if plan.get("intent") == "descriptive":
        question_lower = question.lower()
        is_revenue_growth_question = (
            any(t in question_lower for t in ("revenue", "revenues", "net sales", "sales"))
            and any(
                t in question_lower
                for t in ("growth", "grow", "increased", "increase", "drove", "drivers", "factors", "contributed")
            )
        )
        if company_text and is_revenue_growth_question:
            query_prefix = " ".join(part for part in (company_text, period_text) if part)
            search_queries.extend(
                [
                    f"{query_prefix} net sales increased due to higher sales",
                    f"{query_prefix} revenue growth product and regional sales drivers",
                    f"{query_prefix} business segments products services sales growth",
                ]
            )

    search_queries.extend(plan.get("search_requirements", []) or [])
    search_queries.extend(plan.get("retrieval_queries") or [])

    if broadened:
        # On retry, add broader metric and statement-level fallback queries.
        for metric in metrics:
            m_str = str(metric).strip()
            if not m_str:
                continue
            if companies:
                for comp in companies:
                    search_queries.append(f"{comp} {m_str}")
            else:
                search_queries.append(m_str)
        if company_text:
            search_queries.append(f"{company_text} consolidated financial statements")

    cleaned = list(
        dict.fromkeys(
            q.strip() for q in search_queries if isinstance(q, str) and q.strip()
        )
    )
    return cleaned or [question]


def filter_relevant_chunks(
    question: str,
    chunks: list[dict[str, Any]],
    *,
    max_chunks: int | None = None,
    max_chars: int = 12000,
    min_score: float = 0.0,
) -> list[dict[str, Any]]:
    """
    Remove boilerplate, empty, redundant, or sub-threshold chunks while
    respecting the context budget.
    """
    if not chunks:
        return []

    filtered: list[dict[str, Any]] = []
    seen_texts: set[str] = set()
    total_chars = 0

    for chunk in chunks:
        text = (chunk.get("text") or "").strip()
        if not text:
            continue

        score = chunk.get("multi_query_score")
        if score is None:
            score = chunk.get("rerank_score")
        if score is None:
            score = chunk.get("rrf_score", 0.0)
        if score is not None and score < min_score:
            continue

        normalized = " ".join(text.split()).casefold()
        if normalized in seen_texts:
            continue

        # Suppress pure boilerplate if non-boilerplate chunks exist
        is_boilerplate = any(marker in normalized for marker in _BOILERPLATE_MARKERS)
        if is_boilerplate and len(chunks) > 1:
            continue

        if max_chars > 0 and filtered and (total_chars + len(text) > max_chars):
            continue

        seen_texts.add(normalized)
        filtered.append(chunk)
        total_chars += len(text)

        if max_chunks is not None and len(filtered) >= max_chunks:
            break

    # Fall back to top non-empty chunks if all were filtered as boilerplate
    if not filtered:
        for chunk in chunks:
            text = (chunk.get("text") or "").strip()
            if text:
                filtered.append(chunk)
                if max_chunks is not None and len(filtered) >= max_chunks:
                    break

    return filtered


def detect_evidence_conflicts(
    structured_records: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """
    Detect conflicting values reported for the same company, metric,
    reporting period, dimensions, and unit across structured records.
    """
    if not structured_records:
        return []

    groups: dict[tuple, list[dict[str, Any]]] = defaultdict(list)
    for rec in structured_records:
        period = rec.get("period") or {}
        dims = rec.get("dimensions") or {}
        key = (
            (rec.get("company") or "").strip().casefold(),
            (rec.get("metric") or "").strip().casefold(),
            period.get("fiscal_year"),
            period.get("fiscal_period"),
            period.get("period_scope"),
            period.get("start_date"),
            period.get("end_date"),
            period.get("instant_date"),
            tuple(sorted(dims.items())),
            (rec.get("currency") or "").upper(),
            (rec.get("unit") or "").lower(),
        )
        groups[key].append(rec)

    conflicts: list[dict[str, Any]] = []
    for key, items in groups.items():
        distinct_values = {str(item.get("value")) for item in items}
        if len(distinct_values) > 1:
            sample = items[0]
            conflicts.append(
                {
                    "company": sample.get("company"),
                    "metric": sample.get("metric"),
                    "period": sample.get("period"),
                    "dimensions": sample.get("dimensions") or {},
                    "values": sorted(distinct_values),
                    "source_document_ids": [
                        item.get("source_document_id") for item in items
                    ],
                    "message": (
                        f"Conflicting values found for {sample.get('metric')}: "
                        f"{', '.join(sorted(distinct_values))}."
                    ),
                }
            )
    return conflicts


def resolve_documents_for_plan(
    research_plan: dict[str, Any],
    doc_resolver_fn: Callable[..., dict[str, Any]] = resolve_financial_document_ids,
) -> tuple[list[int] | None, str | None]:
    """
    Resolve allowed narrative document IDs for single or multi-company plans.
    Returns (allowed_document_ids, error_message_or_none).
    """
    companies = research_plan.get("companies") or []
    if not companies and research_plan.get("company"):
        companies = [research_plan["company"]]

    companies = [str(c).strip() for c in companies if isinstance(c, str) and str(c).strip()]
    if not companies:
        return None, None

    periods = research_plan.get("periods") or []
    all_doc_ids: list[int] = []
    last_status = None

    for comp in companies:
        try:
            resolution = doc_resolver_fn(
                company_name=comp,
                periods=periods,
            )
        except Exception as exc:
            return [], f"Company document resolution failed: {exc}"

        last_status = resolution.get("status")
        if last_status == "resolved" and resolution.get("document_ids"):
            all_doc_ids.extend(resolution["document_ids"])

    if not all_doc_ids:
        return [], (
            "Company-specific retrieval could not proceed. "
            f"Resolution status: {last_status}. "
            "No matching indexed financial documents were found."
        )

    return sorted(set(all_doc_ids)), None


def run_retrieval_agent(
    question: str,
    research_plan: dict[str, Any] | None = None,
    *,
    limit: int = 3,
    broadened: bool = False,
    search_fn: Callable[..., list[dict[str, Any]]] = hybrid_search,
    doc_resolver_fn: Callable[..., dict[str, Any]] = resolve_financial_document_ids,
    include_structured: bool = False,
) -> dict[str, Any]:
    """
    Execute Agent 2 (Retrieval Agent):
    - Resolves company-scoped document filters
    - Generates/collects multi-query searches
    - Runs hybrid semantic + keyword retrieval
    - Accumulates RRF & rerank scores across queries
    - Filters irrelevant/boilerplate chunks
    - Optionally retrieves structured financial evidence & detects conflicts
    - Returns standardized citations
    """
    plan = research_plan or {}
    allowed_document_ids: list[int] | None = None

    if plan.get("intent") == "descriptive":
        allowed_document_ids, resolution_error = resolve_documents_for_plan(
            plan, doc_resolver_fn=doc_resolver_fn
        )
        if resolution_error:
            return {
                "retrieved_chunks": [],
                "context": "",
                "sources": [],
                "structured_evidence": [],
                "structured_evidence_status": "skipped",
                "structured_evidence_limitations": [],
                "conflicts": [],
                "is_sufficient": False,
                "rag_metadata": {
                    "queries_executed": [],
                    "allowed_document_ids": [],
                    "raw_candidate_count": 0,
                    "filtered_chunk_count": 0,
                },
                "error": resolution_error,
            }

    search_queries = build_search_queries(
        question, plan, broadened=broadened
    )

    unique_results: dict[int, dict[str, Any]] = {}
    per_query_limit = max(limit * 2, 10)

    for query in search_queries:
        results = search_fn(
            query=query,
            limit=per_query_limit,
            allowed_document_ids=allowed_document_ids,
        )

        for result in results:
            chunk_id = result.get("chunk_id")
            if chunk_id is None:
                continue

            query_rrf_score = result.get("rrf_score", 0) or 0
            query_rerank_score = (
                result.get("rerank_score")
                if result.get("rerank_score") is not None
                else query_rrf_score
            )

            existing = unique_results.get(chunk_id)
            if existing is None:
                unique_results[chunk_id] = {
                    **result,
                    "rrf_score": query_rrf_score,
                    "multi_query_score": query_rerank_score,
                    "query_match_count": 1,
                }
                continue

            existing["rrf_score"] += query_rrf_score
            existing["multi_query_score"] += query_rerank_score
            existing["query_match_count"] += 1

            for rank_key in ("semantic_rank", "keyword_rank"):
                new_rank = result.get(rank_key)
                old_rank = existing.get(rank_key)
                if new_rank is not None and (old_rank is None or new_rank < old_rank):
                    existing[rank_key] = new_rank

            new_semantic = result.get("semantic_score")
            old_semantic = existing.get("semantic_score")
            if new_semantic is not None and (
                old_semantic is None or new_semantic > old_semantic
            ):
                existing["semantic_score"] = new_semantic

            old_rerank = existing.get("rerank_score")
            if result.get("rerank_score") is not None and (
                old_rerank is None or result["rerank_score"] > old_rerank
            ):
                existing["rerank_score"] = result["rerank_score"]

    ranked_results = sorted(
        unique_results.values(),
        key=lambda item: (
            -item.get("multi_query_score", 0),
            (
                item.get("semantic_rank")
                if item.get("semantic_rank") is not None
                else float("inf")
            ),
            item.get("chunk_id"),
        ),
    )

    filtered_chunks = filter_relevant_chunks(
        question,
        ranked_results,
        max_chunks=limit,
    )

    context_parts = []
    sources = []

    for chunk in filtered_chunks:
        chunk_text = chunk.get("text", "")
        if chunk_text:
            context_parts.append(chunk_text)

        sources.append(
            {
                "source_type": "narrative_chunk",
                "chunk_id": chunk.get("chunk_id"),
                "document_id": chunk.get("document_id"),
                "document_title": chunk.get("document_title"),
                "text": chunk_text,
                "score": chunk.get("multi_query_score", 0),
                "rrf_score": chunk.get("rrf_score", 0),
                "multi_query_score": chunk.get("multi_query_score", 0),
                "page_number": chunk.get("page_number"),
            }
        )

    structured_evidence: list[dict[str, Any]] = []
    structured_status = "skipped"
    structured_limitations: list[str] = []
    conflicts: list[dict[str, Any]] = []

    if include_structured and plan.get("intent") == "descriptive":
        comp = plan.get("company")
        mets = plan.get("metrics") or []
        pers = plan.get("periods") or []
        if comp and mets and pers:
            res = retrieve_structured_evidence(
                company=comp,
                metrics=mets,
                periods=pers,
                period_scope=plan.get("period_scope"),
                include_prior_period=True,
            )
            structured_evidence = res.get("records", [])
            structured_status = res.get("status", "not_found")
            structured_limitations = res.get("limitations", [])
            conflicts = detect_evidence_conflicts(structured_evidence)

    return {
        "retrieved_chunks": filtered_chunks,
        "context": "\n\n".join(context_parts),
        "sources": sources,
        "structured_evidence": structured_evidence,
        "structured_evidence_status": structured_status,
        "structured_evidence_limitations": structured_limitations,
        "conflicts": conflicts,
        "is_sufficient": bool(filtered_chunks),
        "rag_metadata": {
            "queries_executed": search_queries,
            "allowed_document_ids": allowed_document_ids,
            "raw_candidate_count": len(unique_results),
            "filtered_chunk_count": len(filtered_chunks),
        },
        "error": "",
    }
