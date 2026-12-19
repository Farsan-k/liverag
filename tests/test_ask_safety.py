
from app.validation import (
    FALLBACK_ANSWER,
    answer_numbers_match_context,
    answer_metric_numbers_match_context,
    answer_currency_matches_context,
)
from app.graph.nodes import (
    generate_answer_node,
    _extract_financial_driver_evidence,
    _build_deterministic_financial_summary,
)


# ============================================================
# NUMBER VALIDATION TESTS
# ============================================================

def test_ask_accepts_equivalent_number_formatting():
    context = "The company recorded revenue of 500000 rupees."
    answer = "The revenue was 500,000 rupees."

    assert answer_numbers_match_context(answer, context) is True


def test_number_validator_accepts_lakh_conversion():
    assert answer_numbers_match_context(
        "Revenue was 500000.",
        "Revenue was 5 lakh."
    ) is True


def test_number_validator_accepts_crore_conversion():
    assert answer_numbers_match_context(
        "Revenue was 20000000.",
        "Revenue was 2 crore."
    ) is True


def test_number_validator_accepts_million_conversion():
    assert answer_numbers_match_context(
        "Revenue was 3000000.",
        "Revenue was 3 million."
    ) is True


def test_number_validator_rejects_wrong_lakh_conversion():
    assert answer_numbers_match_context(
        "Revenue was 5000000.",
        "Revenue was 5 lakh."
    ) is False


# ============================================================
# METRIC VALIDATION TESTS
# ============================================================

def test_metric_validator_accepts_multiple_supported_metrics():
    question = "What were revenue and net profit in March 2026?"

    context = (
        "The company recorded revenue of 500000 rupees "
        "and net profit of 123456 rupees in March 2026."
    )

    answer = (
        "Revenue was 500000 rupees and net profit "
        "was 123456 rupees."
    )

    assert answer_metric_numbers_match_context(
        question, answer, context
    ) is True


def test_metric_validator_rejects_wrong_second_metric():
    question = "What were revenue and net profit in March 2026?"

    context = (
        "The company recorded revenue of 500000 rupees "
        "and net profit of 123456 rupees in March 2026."
    )

    answer = (
        "Revenue was 500000 rupees and net profit "
        "was 500000 rupees."
    )

    assert answer_metric_numbers_match_context(
        question, answer, context
    ) is False


def test_metric_validator_rejects_missing_requested_amount():
    question = "What was the net profit in March 2026?"

    context = "Net profit was 123456 rupees in March 2026."

    answer = "The company reported a positive net profit."

    assert answer_metric_numbers_match_context(
        question, answer, context
    ) is False


# ============================================================
# CURRENCY VALIDATION TESTS
# ============================================================

def test_currency_validator_accepts_matching_currency():
    context = "Revenue was ₹500,000."
    answer = "Revenue was ₹500,000."

    assert answer_currency_matches_context(answer, context) is True


def test_currency_validator_rejects_wrong_currency():
    context = "Revenue was ₹500,000."
    answer = "Revenue was $500,000."

    assert answer_currency_matches_context(answer, context) is False


def test_currency_validator_rejects_inr_usd_mismatch():
    context = "Revenue was USD 500,000."
    answer = "Revenue was INR 500,000."

    assert answer_currency_matches_context(answer, context) is False


def test_currency_validator_accepts_rupee_text_format():
    context = "Revenue was 500,000 rupees."
    answer = "Revenue was 500,000 rupees."

    assert answer_currency_matches_context(answer, context) is True


def test_currency_validator_accepts_lakh_conversion():
    assert answer_currency_matches_context(
        "Revenue was ₹500000.",
        "Revenue was ₹5 lakh."
    ) is True


# ============================================================
# FACT LOOKUP WORKFLOW TESTS
# ============================================================

def test_fact_lookup_returns_resolved_database_value():
    state = {
        "question": "What was the revenue?",
        "research_plan": {
            "intent": "fact_lookup",
        },
        "analysis": {
            "facts": [
                {
                    "metric": "Revenue",
                    "status": "resolved",
                    "reporting_period": {
                        "fiscal_year": 2026,
                        "fiscal_period": "FY",
                    },
                    "value": {
                        "value": "500000",
                        "currency": "USD",
                        "source": {
                            "source_document_id": 55,
                        },
                    },
                }
            ],
            "limitations": [],
        },
    }

    result = generate_answer_node(state)

    assert "Revenue" in result["answer"]
    assert "500,000 USD" in result["answer"]
    assert "FY2026" in result["answer"]

    assert len(result["sources"]) == 1
    assert result["sources"][0]["document_id"] == 55


def test_fact_lookup_without_records_does_not_invent_value():
    state = {
        "question": "What was the revenue?",
        "research_plan": {
            "intent": "fact_lookup",
        },
        "analysis": {
            "facts": [],
            "limitations": [],
        },
    }

    result = generate_answer_node(state)

    assert (
        "I couldn't retrieve a reliable financial figure."
        in result["answer"]
    )
    assert result["sources"] == []


def test_fact_lookup_identifies_ambiguous_records():
    state = {
        "question": "What was the revenue?",
        "research_plan": {
            "intent": "fact_lookup",
        },
        "analysis": {
            "facts": [
                {
                    "metric": "Revenue",
                    "status": "ambiguous",
                    "reporting_period": {
                        "fiscal_year": 2026,
                        "fiscal_period": "FY",
                    },
                    "candidates": [
                        {"value": "500000"},
                        {"value": "600000"},
                    ],
                }
            ],
            "limitations": [],
        },
    }

    result = generate_answer_node(state)

    assert "Ambiguous" in result["answer"]
    assert "2" in result["answer"]
    assert result["sources"] == []


# ============================================================
# CALCULATION WORKFLOW TESTS
# ============================================================

def test_unverified_calculation_is_not_presented_as_verified():
    state = {
        "question": "Calculate revenue growth",
        "research_plan": {
            "requires_calculation": True,
        },
        "analysis": {
            "calculations": [
                {
                    "metric": "Revenue Growth",
                    "value": "12.5",
                    "unit": "%",
                    "formula": "Growth formula",
                    "inputs": [],
                    "status": "calculated",
                }
            ],
            "limitations": [],
        },
        "verification_result": False,
        "verification_errors": [
            "Verification failed",
        ],
    }

    result = generate_answer_node(state)

    assert (
        "I couldn't provide a verified financial calculation."
        in result["answer"]
    )
    assert result["sources"] == []


def test_verified_calculation_returns_result_and_sources():
    state = {
        "question": "Calculate revenue growth",
        "research_plan": {
            "requires_calculation": True,
        },
        "analysis": {
            "calculations": [
                {
                    "metric": "Revenue Growth",
                    "value": "12.5",
                    "unit": "%",
                    "formula": (
                        "((Current - Previous) / Previous) * 100"
                    ),
                    "status": "calculated",
                    "inputs": [
                        {
                            "metric": "Revenue",
                            "value": "500000",
                            "currency": "USD",
                            "period": {
                                "label": "FY2026",
                            },
                            "source": {
                                "source_document_id": 55,
                            },
                        }
                    ],
                }
            ],
            "limitations": [],
        },
        "verification_result": True,
        "verification_errors": [],
    }

    result = generate_answer_node(state)

    assert "independently verified" in result["answer"]
    assert "12.5%" in result["answer"]
    assert "Revenue" in result["answer"]

    assert len(result["sources"]) == 1
    assert result["sources"][0]["document_id"] == 55


def test_calculation_without_completed_results_returns_limitation():
    state = {
        "question": "Calculate revenue growth",
        "research_plan": {
            "requires_calculation": True,
        },
        "analysis": {
            "calculations": [],
            "limitations": [],
        },
        "verification_result": True,
        "verification_errors": [],
    }

    result = generate_answer_node(state)

    assert (
        "No completed financial calculation was available"
        in result["answer"]
    )
    assert result["sources"] == []


# ============================================================
# DESCRIPTIVE EVIDENCE EXTRACTION TESTS
# ============================================================

def test_extracts_financial_driver_evidence():
    chunks = [
        {
            "text": (
                "iPhone revenue increased due to strong customer demand."
            ),
            "document_id": 55,
            "page_number": 10,
        }
    ]

    evidence = _extract_financial_driver_evidence(chunks)

    assert len(evidence) == 1
    assert evidence[0]["category"] == "product"
    assert evidence[0]["evidence_type"] == "driver"
    assert evidence[0]["document_id"] == 55
    assert evidence[0]["page_number"] == 10
    assert "strong customer demand" in evidence[0]["text"]


def test_ignores_chunks_without_financial_driver_evidence():
    chunks = [
        {
            "text": "The company operates in several countries.",
            "document_id": 55,
            "page_number": 10,
        }
    ]

    evidence = _extract_financial_driver_evidence(chunks)

    assert evidence == []


def test_ignores_invalid_retrieved_chunks():
    chunks = [
        None,
        {},
        {"text": None},
        {"text": ""},
        {"text": 123},
    ]

    evidence = _extract_financial_driver_evidence(chunks)

    assert evidence == []


# ============================================================
# DESCRIPTIVE ANSWER WORKFLOW TESTS
# ============================================================

def test_descriptive_answer_without_evidence_returns_fallback():
    state = {
        "question": "What drove revenue growth?",
        "research_plan": {
            "intent": "descriptive",
        },
        "context": "",
        "structured_evidence": [],
        "retrieved_chunks": [],
        "sources": [],
    }

    result = generate_answer_node(state)

    assert result["answer"] == FALLBACK_ANSWER
    assert result["sources"] == []


def test_descriptive_answer_uses_financial_driver_evidence():
    state = {
        "question": "What drove iPhone revenue growth?",
        "research_plan": {
            "intent": "descriptive",
        },
        "context": "",
        "structured_evidence": [],
        "retrieved_chunks": [
            {
                "text": (
                    "iPhone revenue increased due to strong "
                    "customer demand."
                ),
                "document_id": 55,
                "page_number": 10,
            }
        ],
        "sources": [],
    }

    result = generate_answer_node(state)

    assert "Reported Financial Drivers" in result["answer"]
    assert "Product Performance" in result["answer"]
    assert "strong customer demand" in result["answer"]

    assert len(result["sources"]) == 1
    assert result["sources"][0]["document_id"] == 55
    assert result["sources"][0]["page_number"] == 10




def test_financial_summary_does_not_overwrite_quarterly_records():
    records = [
        {
            "metric": "Revenue",
            "value": "1000000000",
            "currency": "USD",
            "unit": "USD",
            "dimensions": {},
            "period": {
                "fiscal_year": 2025,
                "fiscal_period": "Q1",
                "period_scope": "standalone",
            },
        },
        {
            "metric": "Revenue",
            "value": "1200000000",
            "currency": "USD",
            "unit": "USD",
            "dimensions": {},
            "period": {
                "fiscal_year": 2026,
                "fiscal_period": "Q1",
                "period_scope": "standalone",
            },
        },
        {
            "metric": "Revenue",
            "value": "2000000000",
            "currency": "USD",
            "unit": "USD",
            "dimensions": {},
            "period": {
                "fiscal_year": 2025,
                "fiscal_period": "Q2",
                "period_scope": "standalone",
            },
        },
        {
            "metric": "Revenue",
            "value": "2500000000",
            "currency": "USD",
            "unit": "USD",
            "dimensions": {},
            "period": {
                "fiscal_year": 2026,
                "fiscal_period": "Q2",
                "period_scope": "standalone",
            },
        },
    ]

    result = _build_deterministic_financial_summary(records)

    assert "Q1" in result
    assert "Q2" in result
    assert "1.000B" in result
    assert "1.200B" in result
    assert "2.000B" in result
    assert "2.500B" in result



def test_financial_summary_does_not_compare_different_currencies():
    records = [
        {
            "metric": "Revenue",
            "value": "1000000000",
            "currency": "USD",
            "unit": "USD",
            "dimensions": {},
            "period": {
                "fiscal_year": 2025,
                "fiscal_period": "FY",
                "period_scope": "annual",
            },
        },
        {
            "metric": "Revenue",
            "value": "1200000000",
            "currency": "EUR",
            "unit": "EUR",
            "dimensions": {},
            "period": {
                "fiscal_year": 2026,
                "fiscal_period": "FY",
                "period_scope": "annual",
            },
        },
    ]

    result = _build_deterministic_financial_summary(records)

    assert "Total Revenue" not in result
    assert "20.00%" not in result




def test_financial_summary_does_not_format_percentages_as_billions():
    records = [
        {
            "metric": "Profit Margin",
            "value": "15.5",
            "currency": None,
            "unit": "%",
            "dimensions": {},
            "period": {
                "fiscal_year": 2025,
                "fiscal_period": "FY",
                "period_scope": "annual",
            },
        },
        {
            "metric": "Profit Margin",
            "value": "18.5",
            "currency": None,
            "unit": "%",
            "dimensions": {},
            "period": {
                "fiscal_year": 2026,
                "fiscal_period": "FY",
                "period_scope": "annual",
            },
        },
    ]

    result = _build_deterministic_financial_summary(records)

    assert "15.5%" in result
    assert "18.5%" in result
    assert "3.00 percentage points" in result
    assert "19.35%" in result
    assert "$0.000B" not in result