"""Agent 5: Report Generation Agent producing structured financial reports and verified Markdown answers."""

from __future__ import annotations

from decimal import Decimal, InvalidOperation
from typing import Any


def format_decimal_value(
    value: str,
    decimal_places: int = 4,
) -> str:
    """Format a Decimal without losing precision for calculations."""
    number = Decimal(str(value))
    formatted = f"{number:,.{decimal_places}f}"
    return formatted.rstrip("0").rstrip(".")


def build_fact_lookup_report(
    question: str,
    analysis: dict[str, Any],
) -> tuple[str, list[dict[str, Any]], dict[str, Any]]:
    """Build formatted answer, sources, and structured report for fact lookups."""
    facts = analysis.get("facts", [])
    limitations = analysis.get("limitations", [])

    if not facts:
        reasons = list(limitations) or [
            "No matching financial records were found in the database."
        ]
        answer = (
            "I couldn't retrieve a reliable financial figure.\n\n"
            + "\n".join(f"- {reason}" for reason in reasons)
        )
        report = {
            "title": "Financial Fact Lookup Report",
            "question": question,
            "intent": "fact_lookup",
            "status": "not_found",
            "summary": answer,
            "evidence_breakdown": {
                "narrative": [],
                "structured_metrics": [],
                "calculated_results": [],
            },
            "citations": [],
            "limitations": reasons,
        }
        return answer, [], report

    sections = []
    sources = []
    seen_source_ids = set()
    structured_items = []

    for fact in facts:
        metric = fact.get("metric", "Financial metric")
        status = fact.get("status")
        reporting_period = fact.get("reporting_period") or {}
        value_data = fact.get("value")

        fiscal_year = reporting_period.get("fiscal_year")
        fiscal_period = reporting_period.get("fiscal_period")
        period_scope = reporting_period.get("period_scope")

        if fiscal_period == "FY" and fiscal_year:
            period_label = f"FY{fiscal_year}"
        elif fiscal_period and fiscal_year:
            period_label = f"{fiscal_period} FY{fiscal_year}"
        else:
            period_label = (
                reporting_period.get("label")
                or "Unspecified reporting period"
            )

        if period_scope:
            period_label += f" ({period_scope})"

        if status == "resolved" and value_data:
            try:
                amount = format_decimal_value(value_data["value"], decimal_places=2)
            except (InvalidOperation, ValueError, TypeError, KeyError):
                sections.append(
                    f"{metric} — {period_label}\n"
                    "The database returned a value that could not be formatted safely."
                )
                continue

            currency = (
                value_data.get("currency")
                or value_data.get("unit")
                or ""
            )

            sections.append(
                f"{metric} — {period_label}\n"
                f"Value: {amount} {currency}".rstrip()
            )
            structured_items.append(
                {
                    "metric": metric,
                    "period": period_label,
                    "value": value_data.get("value"),
                    "formatted_value": amount,
                    "currency": currency,
                    "dimensions": value_data.get("dimensions") or {},
                }
            )

            source = value_data.get("source") or {}
            source_document_id = source.get("source_document_id")

            if source_document_id is not None and source_document_id not in seen_source_ids:
                seen_source_ids.add(source_document_id)
                sources.append(
                    {
                        "source_type": "structured_financial_record",
                        "document_id": source_document_id,
                        "source_document_id": source_document_id,
                        "metric": metric,
                        "reporting_period": period_label,
                        "source": source,
                    }
                )

        elif status == "ambiguous":
            candidate_count = len(fact.get("candidates", []))
            sections.append(
                f"{metric} — {period_label}\n"
                "Status: Ambiguous. Multiple candidate records "
                f"were found ({candidate_count}). "
                "A single value cannot be safely selected."
            )
        else:
            reason = fact.get("reason") or (
                "No matching reliable financial record was found."
            )
            sections.append(
                f"{metric} — {period_label}\n"
                f"Status: Not found. {reason}"
            )

    answer = (
        "Financial fact lookup completed using the PostgreSQL database.\n\n"
        + "\n\n".join(sections)
    )
    if limitations:
        answer += (
            "\n\nAdditional limitations:\n"
            + "\n".join(f"- {item}" for item in limitations)
        )

    report = {
        "title": "Financial Fact Lookup Report",
        "question": question,
        "intent": "fact_lookup",
        "status": analysis.get("fact_resolution_status") or "completed",
        "summary": analysis.get("summary", ""),
        "evidence_breakdown": {
            "narrative": [],
            "structured_metrics": structured_items,
            "calculated_results": [],
        },
        "citations": sources,
        "limitations": limitations,
    }
    return answer, sources, report


def build_calculation_report(
    question: str,
    analysis: dict[str, Any],
    verification_result: bool,
    verification_errors: list[str],
    verification_details: dict[str, Any] | None = None,
) -> tuple[str, list[dict[str, Any]], dict[str, Any]]:
    """Build verified calculation/comparison answer, sources, and structured report."""
    calculations = analysis.get("calculations", [])
    comparisons = analysis.get("comparisons", [])
    trends = analysis.get("trends", [])
    limitations = analysis.get("limitations", [])

    if not verification_result:
        reasons = list(dict.fromkeys(limitations + verification_errors)) or [
            "The financial result could not be independently verified."
        ]
        answer = (
            "I couldn't provide a verified financial calculation.\n\n"
            + "\n".join(f"- {reason}" for reason in reasons)
        )
        report = {
            "title": "Financial Analysis Report (Verification Blocked)",
            "question": question,
            "intent": "calculation",
            "status": "blocked",
            "summary": answer,
            "evidence_breakdown": {
                "narrative": [],
                "structured_metrics": [],
                "calculated_results": [],
            },
            "comparisons": comparisons,
            "trends": trends,
            "verification": verification_details or {"verified": False, "errors": reasons},
            "citations": [],
            "limitations": reasons,
        }
        return answer, [], report

    verified_calculations = [
        calc for calc in calculations if calc.get("status") == "calculated"
    ]

    # Multi-company comparison report when no single calculation items exist
    if not verified_calculations and comparisons:
        comp = comparisons[0]
        lines = [analysis.get("summary") or "Company comparison completed.", ""]
        for metric_name, metric_data in (comp.get("metrics") or {}).items():
            lines.append(f"### {metric_name}")
            for row in metric_data.get("values") or []:
                lines.append(
                    f"- {row['company']} ({row.get('fiscal_period') or ''} FY{row.get('fiscal_year')}): "
                    f"{format_decimal_value(row['value'], 2)} {row.get('currency') or row.get('unit') or ''}".rstrip()
                )
            if metric_data.get("ranking_highest_to_lowest"):
                lines.append(
                    f"Ranking (highest to lowest): {' > '.join(metric_data['ranking_highest_to_lowest'])}"
                )
            lines.append("")
        answer = "\n".join(lines).strip()
        report = {
            "title": "Multi-Company Financial Comparison Report",
            "question": question,
            "intent": "comparison",
            "status": "completed",
            "summary": analysis.get("summary", ""),
            "evidence_breakdown": {
                "narrative": [],
                "structured_metrics": [],
                "calculated_results": [],
            },
            "comparisons": comparisons,
            "trends": trends,
            "verification": verification_details or {"verified": True, "errors": []},
            "citations": [],
            "limitations": limitations,
        }
        return answer, [], report

    if not verified_calculations:
        answer = "No completed financial calculation was available to present."
        report = {
            "title": "Financial Analysis Report",
            "question": question,
            "intent": "calculation",
            "status": "not_found",
            "summary": answer,
            "evidence_breakdown": {
                "narrative": [],
                "structured_metrics": [],
                "calculated_results": [],
            },
            "comparisons": comparisons,
            "trends": trends,
            "verification": verification_details or {"verified": True, "errors": []},
            "citations": [],
            "limitations": limitations,
        }
        return answer, [], report

    sections = []
    calculation_sources = []
    seen_sources = set()

    for calculation in verified_calculations:
        metric = calculation["metric"]
        value = format_decimal_value(calculation["value"])
        unit = calculation["unit"]
        unit_suffix = unit if unit in {"%", "x"} else f" {unit}"

        lines = [
            f"{metric}: {value}{unit_suffix}",
            "",
            f"Formula: {calculation['formula']}",
            "",
            "Financial inputs:",
        ]

        for item in calculation.get("inputs", []):
            amount = format_decimal_value(item["value"], 2)
            currency = item.get("currency") or item.get("unit", "")
            period = item.get("period") or {}
            period_label = period.get("label") or "Unspecified period"

            lines.append(f"- {item['metric']}: {amount} {currency} ({period_label})")

            source = item.get("source") or {}
            source_document_id = source.get("source_document_id")
            if source_document_id is not None:
                lines.append(f"  Source document ID: {source_document_id}")

            fact_id = source.get("fact_id")
            item_metric = item.get("metric")
            source_key = (
                source_document_id,
                fact_id,
                item_metric,
                period.get("label"),
                source.get("source_reference"),
                item.get("value"),
            )
            if source_key not in seen_sources:
                seen_sources.add(source_key)
                calculation_sources.append(
                    {
                        "source_type": "structured_calculation_input",
                        "source_document_id": source_document_id,
                        "document_id": source_document_id,
                        "filename": source.get("filename"),
                        "fact_id": fact_id,
                        "context_ref": source.get("context_ref"),
                        "source_reference": source.get("source_reference"),
                        "metric": item_metric,
                        "value": item.get("value"),
                        "currency": item.get("currency"),
                        "unit": item.get("unit"),
                        "period": period,
                        "dimensions": item.get("dimensions") or {},
                        "evidence": item.get("evidence") or {},
                    }
                )

        sections.append("\n".join(lines))

    answer = (
        "Financial analysis completed and independently verified.\n\n"
        + "\n\n".join(sections)
    )
    if limitations:
        answer += "\n\nLimitations:\n" + "\n".join(f"- {l}" for l in limitations)

    report = {
        "title": "Verified Financial Analysis Report",
        "question": question,
        "intent": "calculation",
        "status": "completed",
        "summary": analysis.get("summary", ""),
        "evidence_breakdown": {
            "narrative": [],
            "structured_metrics": [
                s for s in calculation_sources
            ],
            "calculated_results": verified_calculations,
        },
        "comparisons": comparisons,
        "trends": trends,
        "verification": verification_details or {"verified": True, "errors": []},
        "citations": calculation_sources,
        "limitations": limitations,
    }
    return answer, calculation_sources, report


def build_descriptive_report(
    *,
    question: str,
    answer: str,
    narrative_sources: list[dict[str, Any]],
    driver_evidence: list[dict[str, Any]],
    structured_records: list[dict[str, Any]],
    conflicts: list[dict[str, Any]] | None = None,
    limitations: list[str] | None = None,
    verification: dict[str, Any] | None = None,
) -> tuple[str, list[dict[str, Any]], dict[str, Any]]:
    """Combine narrative, driver, and structured citations into final report output."""
    sources = list(narrative_sources or [])

    for item in driver_evidence:
        sources.append(
            {
                "source_type": "financial_driver_evidence",
                "document_id": item.get("document_id"),
                "page_number": item.get("page_number"),
                "category": item.get("category"),
                "evidence_type": item.get("evidence_type"),
                "text": item.get("text"),
            }
        )

    for record in structured_records:
        provenance = record.get("provenance") or {}
        period = record.get("period") or {}
        sources.append(
            {
                "source_type": "structured_financial_record",
                "source_document_id": (
                    provenance.get("source_document_id")
                    or record.get("source_document_id")
                ),
                "filename": provenance.get("filename"),
                "fact_id": provenance.get("fact_id"),
                "source_reference": provenance.get("source_reference"),
                "metric": record.get("metric"),
                "value": record.get("value"),
                "currency": record.get("currency"),
                "unit": record.get("unit"),
                "period": period,
                "dimensions": record.get("dimensions") or {},
            }
        )

    conflict_list = list(conflicts or [])
    final_answer = answer
    if conflict_list:
        final_answer += (
            "\n\n**Data Conflict Notice:**\n"
            + "\n".join(f"- {c.get('message')}" for c in conflict_list)
        )

    report = {
        "title": "Financial Research Report",
        "question": question,
        "intent": "descriptive",
        "status": "completed",
        "summary": final_answer[:500],
        "evidence_breakdown": {
            "narrative": [
                {
                    "document_id": s.get("document_id"),
                    "page_number": s.get("page_number"),
                    "chunk_id": s.get("chunk_id"),
                }
                for s in narrative_sources or []
            ],
            "structured_metrics": [
                {
                    "metric": r.get("metric"),
                    "value": r.get("value"),
                    "currency": r.get("currency"),
                    "period": r.get("period"),
                    "dimensions": r.get("dimensions") or {},
                }
                for r in structured_records or []
            ],
            "calculated_results": [],
        },
        "conflicts": conflict_list,
        "verification": verification or {"verified": True, "errors": []},
        "citations": sources,
        "limitations": list(limitations or []),
    }
    return final_answer, sources, report
