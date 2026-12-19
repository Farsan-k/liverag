
from app.graph.workflow import research_graph
from app.validation import (
    answer_numbers_match_context,
    answer_metric_numbers_match_context,
    answer_currency_matches_context,
)

question = "What factors drove Apple's revenue growth in fiscal year 2026?"

result = research_graph.invoke({
    "question": question,
    "limit": 5,
})

answer = result.get("answer", "")
context = result.get("context", "")

print("\n========== VALIDATION DIAGNOSTICS ==========")
print("Answer:", answer)
print("Context length:", len(context))

print("\n========== FULL VALIDATION CONTEXT ==========")
print(context)

print("\n1. NUMBER VALIDATION:")
print(answer_numbers_match_context(answer, context))

print("\n2. METRIC VALIDATION:")
print(answer_metric_numbers_match_context(question, answer, context))

print("\n3. CURRENCY VALIDATION:")
print(answer_currency_matches_context(answer, context))

print("\n4. GRAPH ERROR:")
print(result.get("error"))
