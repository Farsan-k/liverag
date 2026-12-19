
import pytest

from app.validation import (
    FALLBACK_ANSWER,
    normalize_financial_number,
    has_matching_time_period,
    has_matching_metric,
    has_matching_metric_period,
    extract_normalized_numbers,
    answer_numbers_match_context,
    is_descriptive_financial_question,
    answer_metric_numbers_match_context,
    answer_currency_matches_context,
    requires_metric_amount,
    has_monetary_amount,
    has_matching_metric_category_amount,
)


# ============================================================
# 1. Financial number normalization
# ============================================================

@pytest.mark.parametrize(
    ("number", "scale", "expected"),
    [
        ("1000", "thousand", "1000000"),
        ("10", "million", "10000000"),
        ("2.5", "billion", "2500000000"),
        ("5", "crore", "50000000"),
        ("3", "lakh", "300000"),
    ],
)
def test_normalize_financial_number(number, scale, expected):
    assert normalize_financial_number(number, scale) == expected


def test_normalize_percentage_does_not_apply_scale():
    assert normalize_financial_number(
        "15.06",
        scale="million",
        is_percentage=True,
    ) == "15.06"


def test_normalize_invalid_scale():
    with pytest.raises(ValueError):
        normalize_financial_number("10", "trillion")


# ============================================================
# 2. Time period validation
# ============================================================

def test_matching_time_period_returns_true():
    assert has_matching_time_period(
        "What was revenue in FY2025?",
        "Net sales were 416161 in FY2025.",
    )


def test_matching_time_period_rejects_wrong_year():
    assert not has_matching_time_period(
        "What was revenue in FY2025?",
        "Net sales were 416161 in FY2024.",
    )


def test_matching_time_period_rejects_missing_year():
    assert not has_matching_time_period(
        "What was revenue in FY2025?",
        "Net sales were 416161.",
    )


def test_matching_time_period_accepts_question_without_period():
    assert has_matching_time_period(
        "What was the revenue?",
        "Net sales were 416161.",
    )


def test_matching_time_period_checks_month():
    assert has_matching_time_period(
        "What was revenue in March?",
        "Revenue increased during March.",
    )

    assert not has_matching_time_period(
        "What was revenue in March?",
        "Revenue increased during April.",
    )


# ============================================================
# 3. Metric validation
# ============================================================

def test_matching_metric_returns_true():
    assert has_matching_metric(
        "What was Apple's revenue?",
        "Apple's net sales were 478834 million.",
    )


def test_matching_metric_rejects_missing_metric():
    assert not has_matching_metric(
        "What was the revenue?",
        "Net income was 100 billion.",
    )


def test_matching_metric_rejects_metric_without_amount():
    assert not has_matching_metric(
        "What was the revenue?",
        "Revenue increased significantly.",
    )


def test_matching_metric_without_requested_metric():
    assert has_matching_metric(
        "Tell me about Apple's performance.",
        "Apple reported strong performance.",
    )


# ============================================================
# 4. Metric and fiscal-year relationship
# ============================================================

def test_metric_period_accepts_matching_year():
    assert has_matching_metric_period(
        "What was the revenue in FY2025?",
        "Net sales were 416161 in FY2025.",
    )


def test_metric_period_rejects_wrong_year():
    assert not has_matching_metric_period(
        "What was the revenue in FY2025?",
        "Net sales were 391035 in FY2024.",
    )


def test_metric_period_rejects_missing_year():
    assert not has_matching_metric_period(
        "What was the revenue in FY2025?",
        "Net sales were 416161.",
    )


def test_metric_period_rejects_year_from_an_unrelated_metric():
    context = (
        "Revenue was 500 billion in FY2025. "
        "Net income was 100 billion in FY2024."
    )

    assert not has_matching_metric_period(
        "What was the net income in FY2025?",
        context,
    )


def test_metric_period_accepts_matching_net_income_year():
    context = (
        "Revenue was 500 billion in FY2025. "
        "Net income was 100 billion in FY2025."
    )

    assert has_matching_metric_period(
        "What was the net income in FY2025?",
        context,
    )



def test_metric_period_accepts_multiline_financial_table():
    context = (
        "Consolidated Statements of Operations\n"
        "(In millions)\n"
        "FY2026 FY2025 FY2024\n"
        "Total net sales 478834 416161 391035"
    )

    assert has_matching_metric_period(
        "What was Apple's revenue in FY2026?",
        context,
    )


def test_metric_period_accepts_table_with_separate_header_line():
    context = (
        "Balance Sheet\n"
        "Total assets\n"
        "FY2026 404548\n"
        "FY2025 359241"
    )

    assert has_matching_metric_period(
        "What were total assets in FY2026?",
        context,
    )


def test_metric_period_rejects_year_from_an_unrelated_table_row():
    context = (
        "Financial Results\n"
        "Revenue 500000 FY2025\n"
        "Net income 100000 FY2024"
    )

    assert not has_matching_metric_period(
        "What was net income in FY2025?",
        context,
    )



def test_metric_period_without_requested_period():
    assert has_matching_metric_period(
        "What was Apple's revenue?",
        "Net sales were 478834 million.",
    )


# ============================================================
# 5. Number extraction
# ============================================================

def test_extract_normalized_numbers():
    numbers = extract_normalized_numbers(
        "Revenue was 478.834 billion and profit was 100 million."
    )

    assert "478834000000" in numbers
    assert "100000000" in numbers


def test_extract_normalized_numbers_excludes_years():
    numbers = extract_normalized_numbers(
        "Revenue was 416161 in FY2025.",
        exclude_years=True,
    )

    assert "416161" in numbers
    assert "2025" not in numbers


def test_extract_normalized_numbers_handles_percentages():
    numbers = extract_normalized_numbers("Revenue increased by 15.06%.")

    assert "15.06" in numbers


# ============================================================
# 6. Answer number validation
# ============================================================

def test_answer_numbers_match_context():
    assert answer_numbers_match_context(
        "Apple revenue was 478834 million.",
        "Apple net sales were 478834 million.",
    )


def test_answer_numbers_reject_unsupported_number():
    assert not answer_numbers_match_context(
        "Apple revenue was 500 billion.",
        "Apple net sales were 478834 million.",
    )


def test_answer_without_numbers_matches_context():
    assert answer_numbers_match_context(
        "Apple experienced strong revenue growth.",
        "Apple reported strong revenue growth.",
    )


# ============================================================
# 7. Descriptive question detection
# ============================================================

@pytest.mark.parametrize(
    "question",
    [
        "What factors drove Apple's revenue growth?",
        "What drove Apple's revenue growth?",
        "Why did Apple's revenue increase?",
        "What were the main drivers behind revenue growth?",
        "How did Apple's revenue perform?",
    ],
)
def test_descriptive_financial_question(question):
    assert is_descriptive_financial_question(question)


def test_non_descriptive_question():
    assert not is_descriptive_financial_question(
        "What was Apple's total revenue in FY2026?"
    )


# ============================================================
# 8. Answer metric number validation
# ============================================================

def test_descriptive_answer_does_not_require_metric_amount():
    assert answer_metric_numbers_match_context(
        "What factors drove Apple's revenue growth in FY2026?",
        "Higher iPhone sales contributed to revenue growth.",
        "Apple reported higher net sales in FY2026.",
    )


def test_metric_answer_requires_supported_amount():
    assert answer_metric_numbers_match_context(
        "What was Apple's revenue?",
        "Revenue was 478834 million.",
        "Net sales were 478834 million.",
    )


def test_metric_answer_rejects_unsupported_amount():
    assert not answer_metric_numbers_match_context(
        "What was Apple's revenue?",
        "Revenue was 500 billion.",
        "Net sales were 478834 million.",
    )


# ============================================================
# 9. Currency validation
# ============================================================

def test_currency_matches_context():
    assert answer_currency_matches_context(
        "Revenue was $478834 million.",
        "Net sales were $478834 million.",
    )


def test_currency_rejects_wrong_currency():
    assert not answer_currency_matches_context(
        "Revenue was ₹478834 million.",
        "Net sales were $478834 million.",
    )


def test_currency_rejects_unsupported_amount():
    assert not answer_currency_matches_context(
        "Revenue was $500 million.",
        "Net sales were $478834 million.",
    )


def test_currency_without_currency_claims():
    assert answer_currency_matches_context(
        "Revenue increased significantly.",
        "Net sales increased significantly.",
    )


# ============================================================
# 10. Explicit monetary amount requirements
# ============================================================

@pytest.mark.parametrize(
    "question",
    [
        "How much revenue did Apple generate?",
        "What was the total amount of revenue?",
        "What is the revenue amount?",
        "What is the value of total assets?",
    ],
)
def test_requires_metric_amount(question):
    assert requires_metric_amount(question)


def test_does_not_require_amount_for_descriptive_question():
    assert not requires_metric_amount(
        "What factors drove Apple's revenue growth?"
    )


# ============================================================
# 11. Monetary amount detection
# ============================================================

@pytest.mark.parametrize(
    "text",
    [
        "$478.834 billion",
        "USD 478834 million",
        "₹500 crore",
        "100 million dollars",
        "500 lakh INR",
    ],
)
def test_has_monetary_amount(text):
    assert has_monetary_amount(text)


def test_rejects_text_without_monetary_amount():
    assert not has_monetary_amount(
        "Apple reported strong revenue growth."
    )


# ============================================================
# 12. Category and metric amount validation
# ============================================================

def test_category_revenue_amount_matches():
    assert has_matching_metric_category_amount(
        "What was iPhone revenue?",
        "iPhone net sales were $254098 million.",
    )


def test_category_revenue_rejects_missing_amount():
    assert not has_matching_metric_category_amount(
        "What was iPhone revenue?",
        "iPhone sales increased significantly.",
    )


def test_category_revenue_rejects_missing_category():
    assert not has_matching_metric_category_amount(
        "What was iPhone revenue?",
        "Mac net sales were $37929 million.",
    )


def test_category_validation_without_category():
    assert has_matching_metric_category_amount(
        "What was Apple's total revenue?",
        "Total net sales were $478834 million.",
    )


# ============================================================
# 13. Fallback answer
# ============================================================

def test_fallback_answer_exists():
    assert isinstance(FALLBACK_ANSWER, str)
    assert FALLBACK_ANSWER.strip()
