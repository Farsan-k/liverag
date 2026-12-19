
import math

from app.vector_store import hybrid_search


DOCUMENT_ID = 1967
TOP_K = 10

EVALUATION_QUERIES = [
    {
        "id": 1,
        "question": "What factors drove Apple's revenue growth in FY2026?"
    },
    {
        "id": 2,
        "question": "How did Apple's iPhone revenue perform in FY2026?"
    },
    {
        "id": 3,
        "question": "How did Apple's Services revenue grow in FY2026?"
    },
    {
        "id": 4,
        "question": "Which geographic regions contributed to Apple's revenue growth?"
    },
    {
        "id": 5,
        "question": "How did Apple's product revenue compare with Services revenue in FY2026?"
    },
]


# Relevance scale:
# 3 = Highly relevant
# 2 = Relevant
# 1 = Partially relevant
# 0 = Irrelevant

RELEVANCE_GRADES = {
    1: {
        3340: 3,
        3379: 2,
        3341: 3,
        3421: 1,
        3339: 3,
        3338: 2,
        3419: 2,
        3158: 0,
        3336: 3,
        3221: 0,
    },
    2: {
        3340: 3,
        3421: 1,
        3341: 0,
        3379: 1,
        3339: 3,
        3419: 3,
        3413: 1,
        3336: 2,
        3338: 2,
        3325: 0,
    },
    3: {
        3340: 2,
        3379: 3,
        3421: 1,
        3339: 3,
        3341: 3,
        3419: 2,
        3221: 0,
        3035: 1,
        3043: 0,
        3158: 0,
    },
    4: {
    3336: 3,
    3338: 2,
    4075: 0,
    3379: 0,
    3421: 1,
    3340: 0,
    4076: 0,
    3339: 0,
    3158: 0,
    3221: 0,
    3335: 3,
    },
    5: {
        3340: 2,
        3379: 3,
        3341: 1,
        3421: 0,
        3339: 3,
        3420: 2,
        3419: 3,
        3221: 0,
        3158: 0,
        3415: 1,
    },
}


# IMPORTANT:
# Recall requires the total number of relevant chunks
# across the complete evaluation corpus for each query.
#
# We have only judged the retrieved top-10 chunks so far.
# Do not invent these totals.
#
# Fill these values after separately identifying and judging
# all relevant chunks for each question.

TOTAL_RELEVANT_CHUNKS = {
    1: None,
    2: None,
    3: None,
    4: None,
    5: None,
}


def dcg_at_k(grades, k):

    score = 0.0

    for rank, relevance in enumerate(grades[:k], start=1):
        gain = (2 ** relevance) - 1
        discount = math.log2(rank + 1)

        score += gain / discount

    return score


def ndcg_at_k(grades, k):

    actual_dcg = dcg_at_k(grades, k)

    ideal_grades = sorted(grades, reverse=True)
    ideal_dcg = dcg_at_k(ideal_grades, k)

    if ideal_dcg == 0:
        return 0.0

    return actual_dcg / ideal_dcg


def calculate_metrics(grades, total_relevant=None):

    relevant_count = sum(
        1 for grade in grades if grade >= 2
    )

    precision_5 = (
        sum(1 for grade in grades[:5] if grade >= 2)
        / min(5, len(grades))
        if grades else 0.0
    )

    precision_10 = (
        sum(1 for grade in grades[:10] if grade >= 2)
        / min(10, len(grades))
        if grades else 0.0
    )

    # Recall is only valid when the total relevant
    # ground-truth count is known.
    recall_10 = None

    if total_relevant is not None:

        if total_relevant < relevant_count:
            raise ValueError(
                "Total relevant chunks cannot be smaller "
                "than relevant chunks retrieved."
            )

        recall_10 = (
            relevant_count / total_relevant
            if total_relevant > 0
            else 0.0
        )

    reciprocal_rank = 0.0

    for rank, grade in enumerate(grades, start=1):

        if grade >= 2:
            reciprocal_rank = 1 / rank
            break

    return {
        "precision@5": precision_5,
        "precision@10": precision_10,
        "recall@10": recall_10,
        "ndcg@10": ndcg_at_k(grades, 10),
        "mrr": reciprocal_rank,
        "relevant_chunks_in_top10": relevant_count,
        "total_relevant_chunks": total_relevant,
    }


def evaluate_query(query_data):

    question_id = query_data["id"]
    question = query_data["question"]

    print("\n" + "=" * 80)
    print(f"QUESTION {question_id}: {question}")
    print("=" * 80)

    results = hybrid_search(
        query=question,
        limit=TOP_K,
        allowed_document_ids=[DOCUMENT_ID],
    )

    grades = RELEVANCE_GRADES[question_id]

    print(f"\nRetrieved chunks: {len(results)}")

    if len(results) != TOP_K:
        print(
            f"Expected {TOP_K} results, "
            f"but received {len(results)}."
        )
        print("Metrics not calculated.")
        return None

    ranked_grades = []

    for rank, result in enumerate(results, start=1):

        chunk_id = result.get("chunk_id")
        grade = grades.get(chunk_id)

        if grade is None:

            print(
                f"\nRANK {rank} | "
                f"Chunk ID: {chunk_id} | "
                "Relevance: NOT GRADED"
            )

        else:

            print(
                f"\nRANK {rank} | "
                f"Chunk ID: {chunk_id} | "
                f"Relevance: {grade}"
            )

        print("Page:", result.get("page_number"))
        print("Text:", result.get("text", "")[:350])

        ranked_grades.append(grade)

    if any(grade is None for grade in ranked_grades):

        print("\nMetrics not calculated: some chunks are not graded.")
        return None

    metrics = calculate_metrics(
        ranked_grades,
        TOTAL_RELEVANT_CHUNKS[question_id],
    )

    print("\n---------- METRICS ----------")

    for metric, value in metrics.items():

        if value is None:
            print(f"{metric}: NOT AVAILABLE (ground truth pending)")

        elif isinstance(value, float):
            print(f"{metric}: {value:.4f}")

        else:
            print(f"{metric}: {value}")

    return metrics


def main():

    print("\n========== MULTI-QUESTION METRICS EVALUATION ==========")

    all_metrics = {}

    for query_data in EVALUATION_QUERIES:

        question_id = query_data["id"]

        metrics = evaluate_query(query_data)

        if metrics is not None:
            all_metrics[question_id] = metrics

    print("\n========== OVERALL SUMMARY ==========")

    if len(all_metrics) != len(EVALUATION_QUERIES):

        print("Evaluation incomplete. Check the missing grades/results.")
        return

    metric_names = [
        "precision@5",
        "precision@10",
        "ndcg@10",
        "mrr",
    ]

    for metric in metric_names:

        average = sum(
            result[metric]
            for result in all_metrics.values()
        ) / len(all_metrics)

        print(f"Average {metric}: {average:.4f}")

    # Only report average recall when every query has
    # a verified ground-truth relevant-chunk count.
    if all(
        result["recall@10"] is not None
        for result in all_metrics.values()
    ):

        average_recall = sum(
            result["recall@10"]
            for result in all_metrics.values()
        ) / len(all_metrics)

        print(f"Average recall@10: {average_recall:.4f}")

    else:

        print(
            "Average recall@10: NOT AVAILABLE "
            "(complete relevance ground truth required)"
        )

    print("\n========== EVALUATION COMPLETED ==========")


if __name__ == "__main__":
    main()
