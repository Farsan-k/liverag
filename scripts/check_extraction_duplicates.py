
from collections import Counter

from app.analysis.service import extract_financial_document


def main():
    result = extract_financial_document(4)

    metrics = [
        metric for metric in result.metrics
        if metric.metric in ("Revenue", "Net Income")
        and not metric.dimensions
    ]

    print("Total matching extracted facts:", len(metrics))

    counts = Counter(
        (
            metric.metric,
            str(metric.value),
            metric.currency,
            metric.period.start_date,
            metric.period.end_date,
            tuple(sorted(metric.dimensions.items())),
        )
        for metric in metrics
    )

    print("\nDuplicate groups:")

    for key, count in counts.items():
        if count > 1:
            print("\n", key)
            print("Occurrences:", count)

    print("\nTotal distinct financial fact groups:", len(counts))


if __name__ == "__main__":
    main()
