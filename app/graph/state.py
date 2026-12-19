
from typing import TypedDict, Any, NotRequired


class ResearchPlan(TypedDict, total=False):
    company: str
    companies: list[str]
    metrics: list[str]
    periods: list[str]
    period_scope: str | None
    analysis_type: str
    intent: str
    requires_calculation: bool
    search_requirements: list[str]
    retrieval_queries: list[str]


class FinancialAnalysis(TypedDict, total=False):
    summary: str
    calculations: list[dict[str, Any]]
    comparisons: list[dict[str, Any]]
    trends: list[dict[str, Any]]
    insights: list[str]
    limitations: list[str]


class VerificationDetails(TypedDict, total=False):
    verified: bool
    errors: list[str]
    warnings: list[str]
    calculations: list[dict[str, Any]]


class ResearchState(TypedDict):
    question: str
    limit: int

    research_plan: NotRequired[ResearchPlan]

    retrieved_chunks: NotRequired[list[dict[str, Any]]]
    context: NotRequired[str]
    sources: NotRequired[list[dict[str, Any]]]
    rag_metadata: NotRequired[dict[str, Any]]
    conflicts: NotRequired[list[dict[str, Any]]]

    is_sufficient: NotRequired[bool]

    structured_evidence: NotRequired[list[dict[str, Any]]]
    structured_evidence_status: NotRequired[str]
    structured_evidence_limitations: NotRequired[list[str]]

    fact_results: NotRequired[list[dict[str, Any]]]
    fact_resolution_status: NotRequired[str]
    fact_resolution_reason: NotRequired[str]

    analysis: NotRequired[FinancialAnalysis]

    verification_result: NotRequired[bool]
    verification_errors: NotRequired[list[str]]
    verification_details: NotRequired[VerificationDetails]

    retry_count: NotRequired[int]
    max_retries: NotRequired[int]

    agent_trace: NotRequired[list[dict[str, Any]]]
    report: NotRequired[dict[str, Any]]

    answer: NotRequired[str]
    error: NotRequired[str]
