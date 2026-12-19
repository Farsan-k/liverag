import re
from decimal import Decimal, InvalidOperation
from typing import Any

from app.agents.analysis_agent import analyze_research_plan
from app.agents.report_agent import (
    build_calculation_report,
    build_descriptive_report,
    build_fact_lookup_report,
)
from app.agents.research_agent import (
    ResearchPlan,
    create_research_plan,
    generate_retrieval_queries,
)
from app.agents.retrieval_agent import (
    detect_evidence_conflicts,
    run_retrieval_agent,
)
from app.agents.verification_agent import verify_analysis, verify_rag_answer
from app.analysis.query_service import retrieve_structured_evidence
from app.crud import resolve_financial_document_ids
from app.graph.state import ResearchState
from app.llm import generate_answer
from app.validation import (
    FALLBACK_ANSWER,
    answer_currency_matches_context,
    answer_metric_numbers_match_context,
    answer_numbers_match_context,
    has_matching_metric,
    has_matching_metric_category_amount,
    has_matching_metric_period,
    has_matching_time_period,
    requires_metric_amount,
)
from app.vector_store import hybrid_search


def _append_trace(
    state: ResearchState,
    agent: str,
    status: str,
    detail: str = "",
) -> list[dict[str, Any]]:
    trace = list(state.get("agent_trace") or [])
    trace.append({"agent": agent, "status": status, "detail": detail})
    return trace


def research_node(state: ResearchState) -> dict:
    """
    Agent 1 (Research Agent): Analyze the user's financial question and create
    a structured research plan with retrieval queries.
    """

    question = state["question"]

    try:
        plan = create_research_plan(question)
        plan_data = plan.model_dump()
        retrieval_queries = generate_retrieval_queries(
            question=question,
            plan=plan,
        )
        plan_data["retrieval_queries"] = retrieval_queries

        return {
            "research_plan": plan_data,
            "error": "",
            "agent_trace": _append_trace(
                state, "research_agent", "completed", f"intent={plan_data.get('intent')}"
            ),
        }

    except Exception as exc:
        return {
            "research_plan": {},
            "error": f"Research planning failed: {exc}",
            "answer": FALLBACK_ANSWER,
            "sources": [],
            "is_sufficient": False,
            "agent_trace": _append_trace(
                state, "research_agent", "failed", str(exc)
            ),
        }


def retrieve_node(state: ResearchState) -> dict:
    """
    Agent 2 (Retrieval Agent): Retrieve relevant financial document chunks using
    multi-query hybrid semantic and keyword search, relevance filtering, and
    company-scoped document filtering.
    """

    question = state["question"]
    limit = state.get("limit", 3)
    research_plan = state.get("research_plan", {})
    broadened = (state.get("retry_count", 0) or 0) > 0

    result = run_retrieval_agent(
        question=question,
        research_plan=research_plan,
        limit=limit,
        broadened=broadened,
        search_fn=hybrid_search,
        doc_resolver_fn=resolve_financial_document_ids,
        include_structured=False,
    )

    if result.get("error"):
        return {
            "retrieved_chunks": [],
            "context": "",
            "sources": [],
            "rag_metadata": result.get("rag_metadata", {}),
            "is_sufficient": False,
            "answer": "",
            "error": result["error"],
            "agent_trace": _append_trace(
                state, "retrieval_agent", "failed", result["error"]
            ),
        }

    return {
        "retrieved_chunks": result["retrieved_chunks"],
        "context": result["context"],
        "sources": result["sources"],
        "rag_metadata": result.get("rag_metadata", {}),
        "is_sufficient": result["is_sufficient"],
        "error": "",
        "agent_trace": _append_trace(
            state,
            "retrieval_agent",
            "completed",
            f"chunks={len(result['retrieved_chunks'])}, broadened={broadened}",
        ),
    }


def structured_evidence_node(state: ResearchState) -> dict:
    """
    Retrieve structured financial evidence from PostgreSQL
    for descriptive financial research questions and detect conflicts.
    """

    research_plan = state.get("research_plan", {})
    intent = research_plan.get("intent")

    if intent != "descriptive":
        return {
            "structured_evidence": [],
            "structured_evidence_status": "skipped",
            "structured_evidence_limitations": [],
            "conflicts": [],
        }

    company = research_plan.get("company")
    metrics = research_plan.get("metrics") or []
    periods = research_plan.get("periods") or []
    period_scope = research_plan.get("period_scope")

    if not company or not metrics or not periods:
        limitations = []
        if not company:
            limitations.append("Company was not identified in the research plan.")
        if not metrics:
            limitations.append("No financial metrics were identified.")
        if not periods:
            limitations.append("No reporting periods were identified.")

        return {
            "structured_evidence": [],
            "structured_evidence_status": "skipped",
            "structured_evidence_limitations": limitations,
            "conflicts": [],
        }

    try:
        result = retrieve_structured_evidence(
            company=company,
            metrics=metrics,
            periods=periods,
            period_scope=period_scope,
            include_prior_period=True,
        )

        records = result.get("records", [])
        status = result.get("status", "not_found")
        limitations = result.get("limitations", [])
        conflicts = detect_evidence_conflicts(records)

        return {
            "structured_evidence": records,
            "structured_evidence_status": status,
            "structured_evidence_limitations": limitations,
            "conflicts": conflicts,
        }

    except Exception as exc:
        return {
            "structured_evidence": [],
            "structured_evidence_status": "failed",
            "structured_evidence_limitations": [
                f"Structured financial evidence retrieval failed: {exc}"
            ],
            "conflicts": [],
        }




def _build_combined_evidence_context(state: ResearchState) -> str:
    """
    Combine narrative PDF evidence and structured PostgreSQL
    financial evidence into one context for validation and LLM use.

    Preserves financial dimensions and source provenance.
    """

    narrative_context = state.get("context", "") or ""
    structured_records = state.get("structured_evidence", []) or []

    sections = []

    if narrative_context.strip():
        sections.append(
            "NARRATIVE FINANCIAL DOCUMENT EVIDENCE:\n"
            "The following information was retrieved from indexed "
            "financial document chunks.\n\n"
            + narrative_context
        )

    if structured_records:
        structured_lines = []

        for index, record in enumerate(structured_records, start=1):
            metric = record.get("metric") or "Financial metric"
            value = record.get("value")
            currency = record.get("currency")
            unit = record.get("unit")

            period = record.get("period") or {}
            provenance = record.get("provenance") or {}

            fiscal_year = period.get("fiscal_year")
            fiscal_period = period.get("fiscal_period")
            period_scope = period.get("period_scope")

            if fiscal_period == "FY" and fiscal_year:
                period_label = f"FY{fiscal_year}"
            elif fiscal_period and fiscal_year:
                period_label = f"{fiscal_period} FY{fiscal_year}"
            else:
                period_label = (
                    period.get("period_label")
                    or "Unspecified reporting period"
                )

            if period_scope:
                period_label += f" ({period_scope})"

            dimensions = record.get("dimensions") or {}

            dimension_labels = []

            for axis, member in dimensions.items():
                axis_name = (
                    str(axis)
                    .split(":")[-1]
                    .replace("Axis", "")
                )

                member_name = str(member).split(":")[-1]

                if member_name.endswith("Member"):
                    member_name = member_name[:-6]

                # Convert CamelCase into readable text.
                member_name = re.sub(
                    r"(?<!^)(?=[A-Z])",
                    " ",
                    member_name,
                )

                axis_name = re.sub(
                    r"(?<!^)(?=[A-Z])",
                    " ",
                    axis_name,
                )

                dimension_labels.append(
                    f"{axis_name.strip()}: {member_name.strip()}"
                )

            dimension_text = (
                "; ".join(dimension_labels)
                if dimension_labels
                else "Consolidated / no dimensions"
            )

            if currency:
                amount_label = str(currency)
            elif unit:
                amount_label = str(unit)
            else:
                amount_label = "Unit unspecified"

            source_document_id = (
                provenance.get("source_document_id")
                or record.get("source_document_id")
            )

            source_reference = (
                provenance.get("source_reference")
                or provenance.get("fact_id")
                or "Not available"
            )

            filename = provenance.get("filename")
            fact_id = provenance.get("fact_id")

            structured_lines.append(
                f"Record {index}:\n"
                f"Metric: {metric}\n"
                f"Reporting period: {period_label}\n"
                f"Amount: {amount_label} {value}\n"
                f"Dimensions: {dimension_text}\n"
                f"Source document ID: {source_document_id}\n"
                f"SEC fact reference: {fact_id or 'Not available'}\n"
                f"Source reference: {source_reference}\n"
                f"Source filename: {filename or 'Not available'}"
            )

        sections.append(
            "STRUCTURED FINANCIAL DATABASE EVIDENCE:\n"
            "The following are extracted financial records. "
            "Each record represents a separate observation. "
            "Do not combine consolidated figures with dimensional "
            "breakdowns or add overlapping categories together.\n\n"
            + "\n\n".join(structured_lines)
        )

    return "\n\n".join(sections)







def _extract_financial_driver_evidence(
    retrieved_chunks: list[dict],
) -> list[dict]:
    """
    Extract financial driver explanations while preserving section
    headings, evidence categories, and PDF source references.
    """

    subject_pattern = (
        r"Rest of Asia Pacific|Wearables, Home and Accessories|"
        r"Greater China|Americas|Europe|Japan|"
        r"Services|iPhone|iPad|Mac|Products|Product"
    )

    metric_pattern = (
        r"net sales|revenue|gross margin(?: percentage)?"
    )

    verb_pattern = (
        r"increased|decreased|grew|declined|rose|fell"
    )

    causal_pattern = (
        r"due to|primarily due to|mainly due to|"
        r"driven by|primarily driven by|reflecting|"
        r"as a result of|attributable to"
    )

    flat_pattern = (
        r"relatively flat|approximately flat|remained flat"
    )

    extraction_pattern = re.compile(
        rf"\b(?P<subject>{subject_pattern})\s+"
        rf"(?P<metric>{metric_pattern})\s+"
        rf"(?P<verb>{verb_pattern})\b"
        rf"(?P<tail>[^.!?]{{0,300}}"
        rf"(?:{causal_pattern})"
        rf"[^.!?]{{0,200}})",
        re.IGNORECASE,
    )

    flat_extraction_pattern = re.compile(
        rf"\b(?P<subject>{subject_pattern})\s+"
        rf"(?P<metric>{metric_pattern})\s+"
        rf"(?P<tail>[^.!?]{{0,200}}"
        rf"(?:{flat_pattern})"
        rf"[^.!?]{{0,100}})",
        re.IGNORECASE,
    )

    def classify_evidence(subject: str, metric: str) -> str:
        subject = subject.casefold()
        metric = metric.casefold()

        if "gross margin" in metric:
            return "margin"

        if subject in {
            "americas",
            "europe",
            "greater china",
            "japan",
            "rest of asia pacific",
        }:
            return "geography"

        if subject == "services":
            return "service"

        if subject in {
            "iphone",
            "ipad",
            "mac",
            "products",
            "product",
            "wearables, home and accessories",
        }:
            return "product"

        return "other"

    extracted = []
    seen = set()

    for chunk in retrieved_chunks:
        if not isinstance(chunk, dict):
            continue

        raw_text = chunk.get("text", "")

        if not isinstance(raw_text, str) or not raw_text.strip():
            continue

        # Normalize PDF whitespace.
        normalized_text = re.sub(r"[ \t]+", " ", raw_text)
        normalized_text = re.sub(
            r"\s*\n\s*",
            " ",
            normalized_text,
        )
        normalized_text = re.sub(
            r"\s+",
            " ",
            normalized_text,
        ).strip()

        matches = []

        for pattern, evidence_type in [
            (extraction_pattern, "driver"),
            (flat_extraction_pattern, "performance"),
        ]:
            for match in pattern.finditer(normalized_text):
                matches.append((match, evidence_type))

        for match, evidence_type in matches:
            subject = match.group("subject")
            metric = match.group("metric")
            verb = match.groupdict().get("verb")

            # Preserve the verb and correct spacing.
            if verb:
                sentence = (
                    f"{subject} {metric} {verb}"
                    f"{match.group('tail')}"
                )
            else:
                sentence = (
                    f"{subject} {metric} "
                    f"{match.group('tail').lstrip()}"
                )

            sentence = re.sub(
                r"\s+",
                " ",
                sentence,
            ).strip()

            sentence = sentence.rstrip(" ,;:")

            if len(sentence) > 350:
                continue

            category = classify_evidence(subject, metric)

            document_id = chunk.get("document_id")
            page_number = chunk.get("page_number")

            identity = (
                document_id,
                page_number,
                sentence.casefold(),
            )

            if identity in seen:
                continue

            seen.add(identity)

            extracted.append({
                "text": sentence,
                "category": category,
                "evidence_type": evidence_type,
                "document_id": document_id,
                "page_number": page_number,
            })

    return extracted




def _build_deterministic_driver_answer(
    question: str,
    driver_evidence: list[dict[str, Any]],
) -> str:
    """
    Build a descriptive financial answer directly from retrieved
    evidence without relying on LLM-generated financial claims.
    """

    if not driver_evidence:
        return (
            "The available retrieved evidence does not contain "
            "enough information to identify the reported growth drivers."
        )

    question_lower = question.lower()

    revenue_question = any(
        term in question_lower
        for term in ["revenue", "net sales", "sales growth"]
    )

    margin_question = any(
        term in question_lower
        for term in ["gross margin", "margin percentage", "profit margin"]
    )

    relevant_evidence = []

    for item in driver_evidence:
        category = item.get("category", "other")
        evidence_type = item.get("evidence_type", "driver")

        # Revenue questions should not mix in gross-margin evidence.
        if revenue_question and not margin_question:
            if category == "margin":
                continue

        relevant_evidence.append(item)

    if not relevant_evidence:
        return (
            "The retrieved evidence does not contain relevant "
            "financial drivers for this question."
        )

    sections = {
        "product": [],
        "service": [],
        "geography": [],
        "margin": [],
        "other": [],
    }

    for item in relevant_evidence:
        category = item.get("category", "other")

        if category not in sections:
            category = "other"

        text = item.get("text", "").strip()
        page = item.get("page_number")
        document_id = item.get("document_id")

        if not text:
            continue

        source = f"Source: page {page}, document {document_id}"

        evidence_type = item.get("evidence_type", "driver")

        sections[category].append({
            "text": text,
            "source": source,
            "evidence_type": evidence_type,
        })

    answer_parts = [
        "### Reported Financial Drivers",
        "",
        "The following factors are explicitly described in the "
        "retrieved financial-document evidence:",
        "",
    ]

    section_titles = {
        "product": "Product Performance",
        "service": "Services Performance",
        "geography": "Geographical Performance",
        "margin": "Gross Margin Factors",
        "other": "Other Evidence",
    }

    for category, title in section_titles.items():
        items = sections[category]

        if not items:
            continue

        answer_parts.append(f"**{title}**")

        for item in items:
            answer_parts.append(
                f"- {item['text']} ({item['source']})"
            )

        answer_parts.append("")

    answer_parts.extend([
        "**Interpretation limitation:**",
        "These statements identify factors reported by the company. "
        "They do not establish the exact numerical contribution "
        "of each factor to total revenue growth.",
    ])

    return "\n".join(answer_parts)








def validate_evidence_node(state: ResearchState) -> dict:
    """
    Validate descriptive research using both narrative
    and structured financial evidence.
    """

    question = state["question"]
    current_retries = state.get("retry_count", 0) or 0

    combined_context = _build_combined_evidence_context(state)

    if not combined_context.strip():
        return {
            "is_sufficient": False,
            "retry_count": current_retries + 1,
            "answer": FALLBACK_ANSWER,
            "sources": [],
            "agent_trace": _append_trace(
                state, "evidence_validator", "insufficient", "empty_context"
            ),
        }

    # 1. Check requested reporting periods.
    time_valid = has_matching_time_period(
        question,
        combined_context,
    )

    # 2. Check requested financial metrics.
    metric_valid = has_matching_metric(
        question,
        combined_context,
    )

    # 3. Check metric and reporting-period relationship.
    metric_period_valid = has_matching_metric_period(
        question,
        combined_context,
    )

    # 4. Validate category-level monetary evidence
    # when the question explicitly requests amounts.
    category_amount_valid = (
        not requires_metric_amount(question)
        or has_matching_metric_category_amount(
            question,
            combined_context,
        )
    )

    is_sufficient = (
        time_valid
        and metric_valid
        and metric_period_valid
        and category_amount_valid
    )

    if not is_sufficient:
        return {
            "is_sufficient": False,
            "retry_count": current_retries + 1,
            "answer": FALLBACK_ANSWER,
            "sources": [],
            "agent_trace": _append_trace(
                state,
                "evidence_validator",
                "insufficient",
                f"time={time_valid}, metric={metric_valid}, period={metric_period_valid}, category={category_amount_valid}",
            ),
        }

    return {
        "is_sufficient": True,
        "answer": "",
        "agent_trace": _append_trace(
            state, "evidence_validator", "sufficient", ""
        ),
    }


def analysis_node(state: ResearchState) -> dict:
    """Agent 3 (Financial Analysis Agent): Execute deterministic analysis or fact lookup."""

    try:
        plan = ResearchPlan.model_validate(
            state.get("research_plan", {})
        )

        analysis = analyze_research_plan(plan)

        return {
            "analysis": analysis,
            "error": "",
            "agent_trace": _append_trace(
                state,
                "analysis_agent",
                "completed",
                analysis.get("summary", ""),
            ),
        }

    except Exception as exc:
        return {
            "analysis": {
                "summary": "",
                "facts": [],
                "fact_resolution_status": "not_found",
                "calculations": [],
                "comparisons": [],
                "trends": [],
                "insights": [],
                "limitations": [
                    f"Financial analysis failed: {exc}"
                ],
            },
            "error": f"Financial analysis failed: {exc}",
            "agent_trace": _append_trace(
                state, "analysis_agent", "failed", str(exc)
            ),
        }


def verification_node(state: ResearchState) -> dict:
    """Agent 4 (Verification Agent): Independently verify financial calculations."""

    analysis = state.get("analysis", {})

    try:
        result = verify_analysis(analysis)

        return {
            "verification_result": result["verified"],
            "verification_errors": result["errors"],
            "verification_details": result,
            "error": "",
            "agent_trace": _append_trace(
                state,
                "verification_agent",
                "passed" if result["verified"] else "blocked",
                "; ".join(result["errors"]) if result["errors"] else "verified",
            ),
        }

    except Exception as exc:
        error = f"Financial verification failed: {exc}"

        return {
            "verification_result": False,
            "verification_errors": [error],
            "verification_details": {
                "verified": False,
                "errors": [error],
                "calculations": [],
            },
            "error": error,
            "agent_trace": _append_trace(
                state, "verification_agent", "failed", error
            ),
        }


def _format_decimal(
    value: str,
    decimal_places: int = 4,
) -> str:
    """Format a Decimal without losing the original calculation."""

    number = Decimal(str(value))

    formatted = f"{number:,.{decimal_places}f}"

    return formatted.rstrip("0").rstrip(".")


def _generate_fact_lookup_response(
    state: ResearchState,
) -> tuple[str, list[dict]]:
    answer, sources, _ = build_fact_lookup_report(
        question=state.get("question", ""),
        analysis=state.get("analysis", {}),
    )
    return answer, sources


def _generate_calculation_response(
    state: ResearchState,
) -> str:
    answer, _, _ = build_calculation_report(
        question=state.get("question", ""),
        analysis=state.get("analysis", {}),
        verification_result=bool(state.get("verification_result")),
        verification_errors=state.get("verification_errors", []),
        verification_details=state.get("verification_details"),
    )
    return answer


def _build_deterministic_financial_summary(records: list[dict]) -> str:
    """Build accurate year-over-year financial summaries from structured records."""

    grouped = {}

    for record in records:
        period = record.get("period") or {}
        fiscal_year = period.get("fiscal_year")

        if fiscal_year not in (2025, 2026):
            continue

        dimensions = record.get("dimensions") or {}
        dimension_key = tuple(sorted(dimensions.items()))

        fiscal_period = period.get("fiscal_period")
        period_scope = period.get("period_scope")

        key = (
            record.get("metric"),
            dimension_key,
            fiscal_period,
            period_scope,
            record.get("currency"),
            record.get("unit"),
        )

        grouped.setdefault(key, {})[fiscal_year] = record

    sections = {
        "Consolidated Revenue": [],
        "Product and Service Breakdown": [],
        "Operating Segment Breakdown": [],
        "Geographical Breakdown": [],
        "Other Dimensional Records": [],
    }

    member_labels = {
        "ProductMember": "Product",
        "ServiceMember": "Services",
        "IPhoneMember": "iPhone",
        "MacMember": "Mac",
        "IPadMember": "iPad",
        "WearablesHomeandAccessoriesMember": (
            "Wearables, Home and Accessories"
        ),
        "AmericasSegmentMember": "Americas",
        "EuropeSegmentMember": "Europe",
        "GreaterChinaSegmentMember": "Greater China",
        "JapanSegmentMember": "Japan",
        "RestOfAsiaPacificSegmentMember": "Rest of Asia Pacific",
        "US": "United States",
        "CN": "China",
        "OtherCountriesMember": "Other Countries",
    }

    for (
        metric,
        dimension_key,
        fiscal_period,
        period_scope,
        currency,
        unit,
    ), year_records in grouped.items():

        if 2025 not in year_records or 2026 not in year_records:
            continue

        current = year_records[2026]
        previous = year_records[2025]

        try:
            current_value = Decimal(str(current["value"]))
            previous_value = Decimal(str(previous["value"]))
        except (InvalidOperation, TypeError, KeyError):
            continue

        dimensions = dict(dimension_key)

        metric_name = str(metric or "").lower()
        unit_name = str(unit or "").strip()

        if unit_name == "%":
            percentage_point_change = current_value - previous_value

            if previous_value == 0:
                growth_text = (
                    f"{percentage_point_change:+.2f} percentage points "
                    "(relative growth not calculable)"
                )
            else:
                growth = (
                    (current_value - previous_value)
                    / abs(previous_value)
                ) * Decimal("100")

                growth_text = (
                    f"{percentage_point_change:+.2f} percentage points "
                    f"(relative growth: {growth:+.2f}%)"
                )

        elif previous_value == 0:
            growth_text = "Not calculable"

        else:
            growth = (
                (current_value - previous_value)
                / abs(previous_value)
            ) * Decimal("100")

            growth_text = f"{growth:+.2f}%"

        if not dimensions and "revenue" in metric_name:
            category = "Consolidated Revenue"
            label = metric

        elif not dimensions:
            category = "Other Dimensional Records"
            label = metric

        elif "srt:ProductOrServiceAxis" in dimensions:
            category = "Product and Service Breakdown"
            member = dimensions["srt:ProductOrServiceAxis"]
            label = member_labels.get(
                member.split(":")[-1],
                member.split(":")[-1].removesuffix("Member"),
            )

        elif "us-gaap:StatementBusinessSegmentsAxis" in dimensions:
            category = "Operating Segment Breakdown"
            member = dimensions[
                "us-gaap:StatementBusinessSegmentsAxis"
            ]
            label = member_labels.get(
                member.split(":")[-1],
                member.split(":")[-1].removesuffix("Member"),
            )

        elif "srt:StatementGeographicalAxis" in dimensions:
            category = "Geographical Breakdown"
            member = dimensions["srt:StatementGeographicalAxis"]
            label = member_labels.get(
                member.split(":")[-1],
                member.split(":")[-1].removesuffix("Member"),
            )

        else:
            continue

        if unit_name == "%":
            previous_display = f"{previous_value}%"
            current_display = f"{current_value}%"

        elif unit_name == "USD":
            previous_display = (
                f"${previous_value / Decimal('1000000000'):,.3f}B"
            )
            current_display = (
                f"${current_value / Decimal('1000000000'):,.3f}B"
            )

        else:
            previous_display = str(previous_value)
            current_display = str(current_value)

        period_label = fiscal_period or "FY"

        line = (
            f"- {label} ({period_label}, {period_scope or 'unspecified'}): "
            f"FY2025 {previous_display} -> "
            f"FY2026 {current_display} "
            f"({growth_text})"
        )

        sections[category].append(line)

    output = ["STRUCTURED FINANCIAL RESULTS"]

    for section_name, lines in sections.items():
        if not lines:
            continue

        output.append(f"\n{section_name}:")
        output.extend(sorted(lines))

    output.append(
        "\nIMPORTANT: Product/service, operating segment, and "
        "geographical figures are separate reporting breakdowns. "
        "Never add these overlapping categories together."
    )

    return "\n".join(output)


def generate_answer_node(state: ResearchState) -> dict:
    """
    Agent 5 (Report Generation Agent):
    Generate the final verified response and structured financial report.
    """

    research_plan = state.get("research_plan", {})
    intent = research_plan.get("intent")
    question = state["question"]

    # 1. Direct financial fact lookup.
    if intent == "fact_lookup":
        answer, sources, report = build_fact_lookup_report(
            question=question,
            analysis=state.get("analysis", {}),
        )

        return {
            "answer": answer,
            "sources": sources,
            "report": report,
            "error": "",
            "agent_trace": _append_trace(
                state, "report_agent", "completed", "fact_lookup"
            ),
        }

    # 2. Verified financial calculations and comparisons.
    if research_plan.get("requires_calculation", False):
        analysis = state.get("analysis", {})
        answer, calculation_sources, report = build_calculation_report(
            question=question,
            analysis=analysis,
            verification_result=bool(state.get("verification_result")),
            verification_errors=state.get("verification_errors", []),
            verification_details=state.get("verification_details"),
        )

        return {
            "answer": answer,
            "sources": calculation_sources,
            "report": report,
            "error": "",
            "agent_trace": _append_trace(
                state, "report_agent", "completed", "calculation"
            ),
        }

    # 3. Descriptive financial research.
    narrative_context = state.get("context", "") or ""
    structured_records = state.get("structured_evidence", []) or []
    conflicts = state.get("conflicts", []) or []

    driver_evidence = _extract_financial_driver_evidence(
        state.get("retrieved_chunks", []) or []
    )

    driver_evidence_context = "\n".join(
        (
            f"[{item['category'].upper()} | "
            f"Page {item['page_number']} | "
            f"Document {item['document_id']}] "
            f"{item['text']}"
        )
        for item in driver_evidence
    )

    combined_context = _build_combined_evidence_context(state)

    if not combined_context.strip() and not driver_evidence:
        return {
            "answer": FALLBACK_ANSWER,
            "sources": [],
            "error": "No financial evidence was available.",
            "agent_trace": _append_trace(
                state, "report_agent", "fallback", "no_evidence"
            ),
        }

    try:
        verification_summary: dict[str, Any] = {
            "verified": True,
            "errors": [],
            "warnings": [c.get("message", "") for c in conflicts],
        }

        if driver_evidence:
            answer = _build_deterministic_driver_answer(
                question=question,
                driver_evidence=driver_evidence,
            )

            if not answer.strip():
                return {
                    "answer": FALLBACK_ANSWER,
                    "sources": [],
                    "error": "Deterministic driver answer was empty.",
                    "agent_trace": _append_trace(
                        state, "report_agent", "fallback", "empty_driver_answer"
                    ),
                }

        else:
            if structured_records and narrative_context.strip():
                llm_context = (
                    "You are answering a descriptive financial "
                    "research question.\n\n"
                    "Use only the supplied financial evidence.\n\n"
                    "STRICT RULES:\n"
                    "1. Do not invent financial figures or causes.\n"
                    "2. Do not calculate financial amounts.\n"
                    "3. Do not claim unsupported contributors.\n"
                    "4. Preserve the meaning of source statements.\n\n"
                    "NARRATIVE FINANCIAL DOCUMENT EVIDENCE:\n"
                    f"{narrative_context}\n"
                )
            else:
                llm_context = combined_context

            llm_answer = generate_answer(
                question=question,
                context=llm_context,
            )

            if llm_answer == FALLBACK_ANSWER:
                return {
                    "answer": FALLBACK_ANSWER,
                    "sources": [],
                    "error": "",
                    "agent_trace": _append_trace(
                        state, "report_agent", "fallback", "llm_fallback"
                    ),
                }

            validation_context = (
                narrative_context + "\n\n" + driver_evidence_context
                if structured_records
                else llm_context
            )

            verification_summary = verify_rag_answer(
                question=question,
                answer=llm_answer,
                context=validation_context,
                conflicts=conflicts,
                require_metric_numbers=True,
            )

            if not verification_summary["verified"]:
                return {
                    "answer": FALLBACK_ANSWER,
                    "sources": [],
                    "verification_result": False,
                    "verification_errors": verification_summary["errors"],
                    "verification_details": verification_summary,
                    "error": (
                        "Generated answer failed evidence validation."
                    ),
                    "agent_trace": _append_trace(
                        state,
                        "report_agent",
                        "blocked",
                        "; ".join(verification_summary["errors"]),
                    ),
                }

            answer = llm_answer

        if structured_records:
            deterministic_summary = (
                _build_deterministic_financial_summary(
                    structured_records
                )
            )
            if deterministic_summary.strip():
                answer += "\n\n" + deterministic_summary

        final_answer, sources, report = build_descriptive_report(
            question=question,
            answer=answer,
            narrative_sources=list(state.get("sources", []) or []),
            driver_evidence=driver_evidence,
            structured_records=structured_records,
            conflicts=conflicts,
            limitations=list(state.get("structured_evidence_limitations", []) or []),
            verification=verification_summary,
        )

        return {
            "answer": final_answer,
            "sources": sources,
            "verification_result": verification_summary["verified"],
            "verification_errors": verification_summary["errors"],
            "verification_details": verification_summary,
            "report": report,
            "error": "",
            "agent_trace": _append_trace(
                state, "report_agent", "completed", "descriptive"
            ),
        }

    except Exception as exc:
        return {
            "answer": FALLBACK_ANSWER,
            "sources": [],
            "error": f"Answer generation failed: {exc}",
            "agent_trace": _append_trace(
                state, "report_agent", "failed", str(exc)
            ),
        }