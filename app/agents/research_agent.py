
import re
from typing import Literal

import ollama
from pydantic import BaseModel, Field, ValidationError

from app.llm import MODEL_NAME


class ResearchPlan(BaseModel):
    """Structured research plan generated from a financial question."""

    company: str | None = Field(
        default=None,
        description="Primary company explicitly identified in the question.",
    )

    companies: list[str] = Field(
        default_factory=list,
        description="All companies explicitly identified in the question (for multi-company comparisons).",
    )

    metrics: list[str] = Field(
        default_factory=list,
        description="Financial metrics requested by the user.",
    )

    dimensions: dict[str, str] = Field(
        default_factory=dict,
        description=(
            "Explicit financial dimensions requested by the user, "
            "such as product, service, or geographic categories."
        ),
    )

    periods: list[str] = Field(
        default_factory=list,
        description="Reporting periods explicitly requested.",
    )

    period_scope: Literal["standalone", "ytd"] | None = Field(
        default=None,
        description=(
            "Explicitly requested standalone or year-to-date "
            "reporting scope."
        ),
    )

    analysis_type: Literal[
        "summary",
        "comparison",
        "trend_analysis",
        "ratio_analysis",
        "growth_analysis",
        "cash_flow_analysis",
        "general_analysis",
    ] = "general_analysis"

    intent: Literal[
        "fact_lookup",
        "calculation",
        "descriptive",
    ] = "descriptive"

    requires_calculation: bool = False

    search_requirements: list[str] = Field(
        default_factory=list,
        description="Specific searches needed to answer the question.",
    )


SYSTEM_PROMPT = """
You are the Research Agent of Finova AI, a financial intelligence system.

Your responsibility is to understand financial questions and produce
an accurate structured research plan.

STRICT EXTRACTION RULES:

1. COMPANY
- Identify the company or companies mentioned in the question.
- Set `company` to the primary company (or first company if comparing multiple).
- Set `companies` to the list of all identified companies.
- Do not invent a company.
- If no company is identifiable, return null for `company` and [] for `companies`.

2. FINANCIAL METRICS
- Extract only metrics requested or clearly necessary.
- Examples: Revenue, Net Income, Gross Profit, Operating Income,
  Cost of Revenue, Operating Expenses, EBITDA, EPS,
  Total Assets, Current Assets, Non-current Assets, Total Liabilities,
  Current Liabilities, Total Equity, Total Debt, Working Capital,
  Operating Cash Flow, Investing Cash Flow, Financing Cash Flow,
  Capital Expenditure, Free Cash Flow, Gross Profit Margin,
  Operating Profit Margin, Net Profit Margin, Current Ratio,
  Quick Ratio, Debt to Equity Ratio, Return on Assets, Return on Equity.
- Do not invent additional metrics.

3. FINANCIAL DIMENSIONS
- Extract product, service, or geographic categories only when explicitly requested.
- Use the XBRL dimension key and member values below when applicable:
  - iPhone -> {"srt:ProductOrServiceAxis": "aapl:IPhoneMember"}
  - Mac -> {"srt:ProductOrServiceAxis": "aapl:MacMember"}
  - iPad -> {"srt:ProductOrServiceAxis": "aapl:IPadMember"}
  - Services -> {"srt:ProductOrServiceAxis": "us-gaap:ServiceMember"}
  - Products -> {"srt:ProductOrServiceAxis": "us-gaap:ProductMember"}
  - Americas -> {"srt:StatementGeographicalAxis": "aapl:AmericasSegmentMember"}
  - Europe -> {"srt:StatementGeographicalAxis": "aapl:EuropeSegmentMember"}
  - Greater China -> {"srt:StatementGeographicalAxis": "aapl:GreaterChinaSegmentMember"}
  - Japan -> {"srt:StatementGeographicalAxis": "aapl:JapanSegmentMember"}
- Return an empty object when no category is explicitly requested.
- Do not assign a product or geographic dimension to total or consolidated company financials.

4. REPORTING PERIODS
- Extract only reporting periods explicitly mentioned.
- Recognize annual periods such as FY2024 and FY2025.
- Recognize quarterly periods such as Q1 FY2026, Q2 FY2026,
  Q3 FY2026 and Q4 FY2026.
- Also recognize reversed formats such as FY2026 Q3.
- Never invent reporting periods.
- Never use "All Time", "Latest", or arbitrary dates
  as reporting periods unless explicitly requested.
- If no reporting period is specified, return an empty list.
- For a period range, identify the relevant periods without
  inventing unsupported dates.

5. REPORTING SCOPE
- Identify standalone when explicitly requested.
- Identify YTD or year-to-date when explicitly requested.
- Never assume standalone or YTD when the user does not specify it.
- Return null when the reporting scope is not specified.

6. ANALYSIS TYPE

Choose the most appropriate category:

- summary: General financial overview or summary.
- comparison: Comparing two or more financial values or companies.
- trend_analysis: Examining changes over time.
- ratio_analysis: Profit margins and financial ratios.
- growth_analysis: Revenue, profit or other growth calculations.
- cash_flow_analysis: Cash flow-specific analysis.
- general_analysis: Other financial questions.

7. INTENT CLASSIFICATION

Choose exactly one intent:

- fact_lookup: The user wants an existing financial figure,
  such as revenue, net income, assets or liabilities.
- calculation: The user explicitly requests a calculation,
  such as growth percentage, profit margin, ratio, working capital,
  free cash flow, or numerical comparison.
- descriptive: The user wants an explanation, interpretation,
  business drivers, causes or general financial discussion.

8. CALCULATION REQUIREMENT

Set requires_calculation to true when the question requires:
- Growth percentage calculations.
- Profit margin calculations.
- Financial ratio calculations.
- Working capital or free cash flow calculations.
- Numerical comparisons or differences.
- Trend calculations.

Set it to false when the user only requests a descriptive
explanation or extraction of an existing financial figure.

9. SEARCH REQUIREMENTS
- Create searches using only the identified company, metrics
  and reporting periods.
- Never invent a reporting period to construct a search.
- If no reporting period is specified, create a search that
  does not assume a particular period.
- Return an empty list if no useful search can be constructed.

10. GENERAL SAFETY
- Never invent financial figures.
- Never invent companies, reporting periods or metrics.
- Do not answer the user's financial question.
- Do not use outside knowledge to fill missing information.
- Return only data matching the structured schema.
"""


def normalize_research_plan(
    question: str,
    plan: ResearchPlan,
) -> ResearchPlan:
    """
    Normalize the LLM-generated research plan using
    deterministic rules based on the original question.

    Supports:
    - Annual fiscal years (FY2024, FY2025)
    - Quarterly periods (Q1 FY2026, FY2026 Q3)
    - Fiscal-year ranges
    - Standalone and YTD reporting scopes
    - Fact lookup, calculation and descriptive intents
    - Single and multi-company identification
    """

    question_lower = question.lower()

    # --------------------------------------------------
    # 0. Synchronize company and companies fields
    # --------------------------------------------------

    companies = [
        c.strip() for c in (plan.companies or [])
        if isinstance(c, str) and c.strip()
    ]
    if plan.company and plan.company.strip():
        primary = plan.company.strip()
        if not any(c.casefold() == primary.casefold() for c in companies):
            companies.insert(0, primary)
        plan.company = primary
    elif companies:
        plan.company = companies[0]
    plan.companies = list(dict.fromkeys(companies))

    # --------------------------------------------------
    # 1. Extract financial metrics from the question
    # --------------------------------------------------

    metric_patterns = {
        "Operating Cash Flow": [
            r"\boperating cash flows?\b",
            r"\bcash flow from operations\b",
            r"\bcash generated by operating activities\b",
        ],
        "Investing Cash Flow": [
            r"\binvesting cash flows?\b",
            r"\bcash flow from investing activities\b",
        ],
        "Financing Cash Flow": [
            r"\bfinancing cash flows?\b",
            r"\bcash flow from financing activities\b",
        ],
        "Free Cash Flow": [
            r"\bfree cash flow\b",
            r"\bfcf\b",
        ],
        "Capital Expenditure": [
            r"\bcapital expenditures?\b",
            r"\bcapex\b",
        ],
        "Net Profit Margin": [
            r"\bnet profit margin\b",
            r"\bnet margin\b",
        ],
        "Gross Profit Margin": [
            r"\bgross profit margin\b",
            r"\bgross margin\b",
        ],
        "Operating Profit Margin": [
            r"\boperating profit margin\b",
            r"\boperating margin\b",
        ],
        "Current Ratio": [
            r"\bcurrent ratio\b",
        ],
        "Quick Ratio": [
            r"\bquick ratio\b",
            r"\bacid test ratio\b",
        ],
        "Debt to Equity Ratio": [
            r"\bdebt[\s-]+to[\s-]+equity(?:\s+ratio)?\b",
        ],
        "Return on Assets": [
            r"\breturn on assets\b",
            r"\broa\b",
        ],
        "Return on Equity": [
            r"\breturn on equity\b",
            r"\broe\b",
        ],
        "Working Capital": [
            r"\bworking capital\b",
        ],
        "Revenue": [
            r"\brevenues?\b",
            r"\bnet sales\b",
        ],
        "Cost of Revenue": [
            r"\bcost of revenues?\b",
            r"\bcost of sales\b",
            r"\bcost of goods sold\b",
            r"\bcogs\b",
        ],
        "Net Income": [
            r"\bnet income\b",
            r"\bnet profit\b",
        ],
        "Operating Income": [
            r"\boperating income\b",
            r"\boperating profit\b",
        ],
        "Operating Expenses": [
            r"\boperating expenses\b",
        ],
        "Research and Development Expenses": [
            r"\bresearch and development(?:\s+expenses)?\b",
            r"\br&d(?:\s+expenses)?\b",
        ],
        "EBITDA": [
            r"\bebitda\b",
        ],
        "EPS": [
            r"\beps\b",
            r"\bearnings per share\b",
        ],
        "Gross Profit": [
            r"\bgross profit\b",
        ],
        "Current Assets": [
            r"\bcurrent assets\b",
        ],
        "Non-current Assets": [
            r"\bnon[\s-]+current assets\b",
        ],
        "Total Assets": [
            r"\btotal assets\b",
        ],
        "Current Liabilities": [
            r"\bcurrent liabilities\b",
        ],
        "Non-current Liabilities": [
            r"\bnon[\s-]+current liabilities\b",
        ],
        "Total Liabilities": [
            r"\btotal liabilities\b",
        ],
        "Total Equity": [
            r"\btotal equity\b",
            r"\bshareholders?['’]?\s+equity\b",
            r"\bstockholders?['’]?\s+equity\b",
        ],
        "Total Debt": [
            r"\btotal debt\b",
        ],
        "Inventory": [
            r"\binventory\b",
            r"\binventories\b",
        ],
        "Cash and Cash Equivalents": [
            r"\bcash and cash equivalents\b",
        ],
    }

    extracted_metrics = []

    for metric, patterns in metric_patterns.items():
        if any(
            re.search(pattern, question_lower)
            for pattern in patterns
        ):
            # Avoid matching "Current Assets" inside "Non-current Assets"
            if metric == "Current Assets" and re.search(
                r"\bnon[\s-]+current assets\b", question_lower
            ) and not re.search(r"(?<!non[\s-])\bcurrent assets\b", question_lower):
                continue
            if metric == "Current Liabilities" and re.search(
                r"\bnon[\s-]+current liabilities\b", question_lower
            ) and not re.search(r"(?<!non[\s-])\bcurrent liabilities\b", question_lower):
                continue
            extracted_metrics.append(metric)

    if extracted_metrics:
        plan.metrics = extracted_metrics

    # --------------------------------------------------
    # 2. Extract explicitly requested product/service/geographic dimensions
    # --------------------------------------------------

    product_dimension = "srt:ProductOrServiceAxis"
    product_dimension_patterns = {
        "aapl:IPhoneMember": [r"\biphones?\b"],
        "aapl:MacMember": [r"\bmacs?\b"],
        "aapl:IPadMember": [r"\bipads?\b"],
        "us-gaap:ServiceMember": [r"\bservices?\b"],
        "us-gaap:ProductMember": [r"\bproducts?\b"],
    }

    geo_dimension = "srt:StatementGeographicalAxis"
    geo_dimension_patterns = {
        "aapl:AmericasSegmentMember": [r"\bamericas\b"],
        "aapl:EuropeSegmentMember": [r"\beurope\b"],
        "aapl:GreaterChinaSegmentMember": [r"\bgreater china\b"],
        "aapl:JapanSegmentMember": [r"\bjapan\b"],
        "aapl:RestOfAsiaPacificSegmentMember": [r"\brest of asia pacific\b"],
    }

    matched_product = {
        member: patterns
        for member, patterns in product_dimension_patterns.items()
        if any(
            re.search(pattern, question_lower)
            for pattern in patterns
        )
    }

    matched_geo = {
        member: patterns
        for member, patterns in geo_dimension_patterns.items()
        if any(
            re.search(pattern, question_lower)
            for pattern in patterns
        )
    }

    # Only assign a single dimension when the question identifies one category.
    # Multi-category questions need a comparison workflow rather than silently
    # selecting one dimension.
    if len(matched_product) == 1 and not matched_geo:
        plan.dimensions = {
            product_dimension: next(iter(matched_product))
        }
    elif len(matched_geo) == 1 and not matched_product:
        plan.dimensions = {
            geo_dimension: next(iter(matched_geo))
        }
    else:
        plan.dimensions = {}

    # --------------------------------------------------
    # 3. Extract quarterly fiscal periods
    # --------------------------------------------------

    quarter_pattern = re.compile(
        r"\b(?:(?P<quarter_first>Q[1-4])\s*[,/-]?\s*"
        r"FY[\s-]?(?P<year_first>\d{4})|"
        r"FY[\s-]?(?P<year_second>\d{4})\s*[,/-]?\s*"
        r"(?P<quarter_second>Q[1-4]))\b",
        flags=re.IGNORECASE,
    )

    quarter_matches = list(
        quarter_pattern.finditer(question)
    )

    quarterly_periods = []

    for match in quarter_matches:
        quarter = (
            match.group("quarter_first")
            or match.group("quarter_second")
        ).upper()

        year = (
            match.group("year_first")
            or match.group("year_second")
        )

        quarterly_periods.append(
            (match.start(), f"{quarter} FY{year}")
        )

    # --------------------------------------------------
    # 4. Extract annual fiscal years
    # --------------------------------------------------

    fiscal_year_matches = list(
        re.finditer(
            r"\b(?:FY[\s-]?|fiscal\s+year\s+|financial\s+year\s+|"
            r"(?:in|for|during)\s+)(\d{4})\b",
            question,
            flags=re.IGNORECASE,
        )
    )

    fiscal_years = []

    for match in fiscal_year_matches:

        # Exclude fiscal years already included in quarters.
        if any(
            match.start() >= quarter.start()
            and match.end() <= quarter.end()
            for quarter in quarter_matches
        ):
            continue

        fiscal_years.append(
            (match.start(), match.group(1))
        )

    # --------------------------------------------------
    # 5. Expand explicitly requested fiscal-year ranges
    # --------------------------------------------------

    range_match = re.search(
        r"\b(?:between|from)\s+FY[\s-]?(\d{4})"
        r"\s+(?:and|to|through)\s+FY[\s-]?(\d{4})\b",
        question,
        flags=re.IGNORECASE,
    )

    if range_match and not quarterly_periods:
        start_year = int(range_match.group(1))
        end_year = int(range_match.group(2))

        if (
            start_year <= end_year
            and end_year - start_year <= 30
        ):
            fiscal_years = [
                (
                    range_match.start(),
                    str(year),
                )
                for year in range(start_year, end_year + 1)
            ]

    # --------------------------------------------------
    # 6. Build normalized reporting periods
    # --------------------------------------------------

    if quarterly_periods:
        plan.periods = [
            period
            for _, period in sorted(quarterly_periods)
        ]

    elif fiscal_years:
        plan.periods = [
            f"FY{year}"
            for _, year in sorted(fiscal_years)
        ]

    else:
        # Do not retain periods invented by the LLM.
        plan.periods = []

    # --------------------------------------------------
    # 7. Extract explicitly requested reporting scope
    # --------------------------------------------------

    standalone_requested = bool(
        re.search(
            r"\b(?:standalone|stand-alone)\b",
            question_lower,
        )
    )

    ytd_requested = bool(
        re.search(
            r"\b(?:ytd|year[\s-]+to[\s-]+date)\b",
            question_lower,
        )
    )

    if standalone_requested and not ytd_requested:
        plan.period_scope = "standalone"

    elif ytd_requested and not standalone_requested:
        plan.period_scope = "ytd"

    else:
        # Never assume a reporting scope.
        plan.period_scope = None

    # --------------------------------------------------
    # 8. Determine descriptive intent
    # --------------------------------------------------

    descriptive_patterns = [
        r"\bwhy\b",
        r"\bwhat factors?\b",
        r"\bwhat drove\b",
        r"\bdrivers?\b",
        r"\bcaused\b",
        r"\bexplain\b",
        r"\bimpact\b",
    ]

    is_descriptive = any(
        re.search(pattern, question_lower)
        for pattern in descriptive_patterns
    )

    # --------------------------------------------------
    # 9. Correct analysis classification
    # --------------------------------------------------

    if is_descriptive:
        plan.analysis_type = "general_analysis"

    elif re.search(
        r"\b(cash flow|cash flows|free cash flow|fcf)\b",
        question_lower,
    ):
        plan.analysis_type = "cash_flow_analysis"

    elif re.search(
        r"\b(margin|margins|financial ratio|ratios|current ratio|quick ratio|"
        r"debt[\s-]+to[\s-]+equity|return on assets|roa|return on equity|roe)\b",
        question_lower,
    ):
        plan.analysis_type = "ratio_analysis"

    elif re.search(
        r"\b(growth|grow|grew|growth rate)\b",
        question_lower,
    ):
        plan.analysis_type = "growth_analysis"

    elif re.search(
        r"\b(compare|comparison|versus|vs\.?)\b",
        question_lower,
    ):
        plan.analysis_type = "comparison"

    elif re.search(
        r"\b(trend|trends|over time)\b",
        question_lower,
    ):
        plan.analysis_type = "trend_analysis"

    elif re.search(
        r"\b(summary|summarize|overview)\b",
        question_lower,
    ):
        plan.analysis_type = "summary"

    # --------------------------------------------------
    # 10. Determine intent and calculation requirement
    # --------------------------------------------------

    calculation_patterns = [
        r"\bcalculate\b",
        r"\bcompute\b",
        r"\bpercentage\b",
        r"\bgrowth rate\b",
        r"\bmargin\b",
        r"\bcurrent ratio\b",
        r"\bquick ratio\b",
        r"\bdebt[\s-]+to[\s-]+equity\b",
        r"\breturn on assets\b",
        r"\breturn on equity\b",
        r"\broa\b",
        r"\broe\b",
        r"\bfree cash flow\b",
        r"\bworking capital\b",
        r"\bcompare\b",
        r"\bcomparison\b",
        r"\bversus\b",
        r"\bvs\.?\b",
        r"\bdifference\b",
        r"\bchange\b",
        r"\btrend\b",
        r"\btrends\b",
    ]

    plan.requires_calculation = (
        not is_descriptive
        and any(
            re.search(pattern, question_lower)
            for pattern in calculation_patterns
        )
    )

    if is_descriptive:
        plan.intent = "descriptive"

    elif plan.requires_calculation:
        plan.intent = "calculation"

    elif plan.metrics:
        plan.intent = "fact_lookup"

    else:
        plan.intent = "descriptive"

    # --------------------------------------------------
    # 11. Generate search requirements deterministically
    # --------------------------------------------------

    search_requirements = []
    target_companies = plan.companies or ([plan.company] if plan.company else [])

    if plan.metrics:
        for metric in plan.metrics:

            if plan.periods:
                for period in plan.periods:
                    if target_companies:
                        for comp in target_companies:
                            parts = [comp, period, metric]
                            if plan.dimensions:
                                parts.append(next(iter(plan.dimensions.values())))
                            if plan.period_scope:
                                parts.append(plan.period_scope)
                            search_requirements.append(" ".join(parts))
                    else:
                        parts = [period, metric]
                        if plan.dimensions:
                            parts.append(next(iter(plan.dimensions.values())))
                        if plan.period_scope:
                            parts.append(plan.period_scope)
                        search_requirements.append(" ".join(parts))

            else:
                if target_companies:
                    for comp in target_companies:
                        parts = [comp, metric]
                        if plan.dimensions:
                            parts.append(next(iter(plan.dimensions.values())))
                        search_requirements.append(" ".join(parts))
                else:
                    parts = [metric]
                    if plan.dimensions:
                        parts.append(next(iter(plan.dimensions.values())))
                    search_requirements.append(" ".join(parts))

    elif target_companies:
        search_requirements.extend(target_companies)

    plan.search_requirements = list(dict.fromkeys(search_requirements))

    return plan


def create_research_plan(question: str) -> ResearchPlan:
    """
    Generate a structured research plan using Ollama
    and normalize it using deterministic Python rules.
    """

    if not question or not question.strip():
        raise ValueError("Research question cannot be empty.")

    try:
        response = ollama.chat(
            model=MODEL_NAME,
            messages=[
                {
                    "role": "system",
                    "content": SYSTEM_PROMPT,
                },
                {
                    "role": "user",
                    "content": question.strip(),
                },
            ],
            format=ResearchPlan.model_json_schema(),
            options={
                "temperature": 0,
            },
        )

        content = response["message"]["content"].strip()

        if not content:
            raise ValueError(
                "Ollama returned an empty research plan."
            )

        # Validate the LLM-generated plan.
        plan = ResearchPlan.model_validate_json(content)

        # Apply deterministic normalization.
        plan = normalize_research_plan(
            question=question.strip(),
            plan=plan,
        )

        return plan

    except ValidationError as exc:
        raise ValueError(
            f"Invalid research plan returned by Ollama: {exc}"
        ) from exc

    except Exception as exc:
        raise RuntimeError(
            f"Research planning failed: {exc}"
        ) from exc



class RetrievalQueryPlan(BaseModel):
    """Retrieval-optimized search queries generated from a research question."""

    queries: list[str] = Field(
        default_factory=list,
        description=(
            "Up to five distinct search queries that retrieve evidence "
            "needed to answer the original financial question."
        ),
    )


RETRIEVAL_QUERY_SYSTEM_PROMPT = """
You are the Retrieval Query Generator for Finova AI.

Your task is to generate up to five search queries that help retrieve
relevant evidence from financial documents.

You will receive:
- The original user question
- The structured research plan

RULES:

1. Preserve the original question's intent.
2. Use the company, metrics, and reporting periods from the research plan.
3. Never invent companies, financial metrics, or reporting periods.
4. Use relevant financial terminology and document terminology.
5. Break complex questions into complementary searches when useful.
6. For geographic or segment questions, include relevant terms such as
   geographic net sales, operating segments, regional performance,
   and segment comparisons when appropriate.
7. For product-versus-service questions, search for both categories
   and their comparative financial evidence.
8. Queries must be concise and suitable for hybrid semantic and keyword search.
9. Do not answer the original question.
10. Avoid duplicate or nearly identical queries.
11. Return no more than five queries.

Return only the structured output.
"""


def generate_retrieval_queries(
    question: str,
    plan: ResearchPlan,
) -> list[str]:
    """
    Generate retrieval-optimized queries using the existing Ollama model.

    Returns an empty list if generation fails, allowing the retrieval
    pipeline to continue using its existing search queries.
    """

    if not question or not question.strip():
        return []

    try:
        response = ollama.chat(
            model=MODEL_NAME,
            messages=[
                {
                    "role": "system",
                    "content": RETRIEVAL_QUERY_SYSTEM_PROMPT,
                },
                {
                    "role": "user",
                    "content": (
                        f"Original question:\n{question.strip()}\n\n"
                        f"Research plan:\n{plan.model_dump_json(indent=2)}"
                    ),
                },
            ],
            format=RetrievalQueryPlan.model_json_schema(),
            options={
                "temperature": 0,
            },
        )

        content = response["message"]["content"].strip()

        if not content:
            return []

        query_plan = RetrievalQueryPlan.model_validate_json(content)

        # Remove empty queries and duplicates while preserving order.
        cleaned_queries = []
        seen_queries = set()

        for query in query_plan.queries:
            if not isinstance(query, str):
                continue

            cleaned_query = " ".join(query.split()).strip()

            if not cleaned_query:
                continue

            normalized_query = cleaned_query.casefold()

            if normalized_query in seen_queries:
                continue

            seen_queries.add(normalized_query)
            cleaned_queries.append(cleaned_query)

            if len(cleaned_queries) == 5:
                break

        return cleaned_queries

    except Exception as exc:
        print(
            f"WARNING: Retrieval query generation failed: {exc}"
        )
        return []
