
from pathlib import Path

from financial_extraction.registry import get_extractor


PROJECT_ROOT = Path("..")

TESTS = [
    {
        "company": "Microsoft",
        "pdf": PROJECT_ROOT / "test_documents" / "MSFT_FY25q4_10K.pdf",
        "page": 50,
    },
    {
        "company": "Apple",
        "pdf": PROJECT_ROOT / "test_documents" / "APPLE_FY25_10K.pdf",
        "page": 33,
    },
]


for test in TESTS:
    print("\n" + "=" * 75)
    print(f"COMPANY: {test['company']}")
    print("=" * 75)

    try:
        extractor = get_extractor(
            company=test["company"],
            pdf_path=test["pdf"],
            page_number=test["page"],
            years=("2025", "2024"),
        )

        result = extractor.extract()

        print(f"Source file: {result.source_file}")
        print(f"Page: {result.page_number}")
        print(f"Records extracted: {len(result.records)}")
        print("\nExtracted records:")

        for record in result.records:
            print(
                f"{record.metric:<55} "
                f"2025={record.values.get('2025')} "
                f"2024={record.values.get('2024')}"
            )

    except Exception as error:
        print(f"ERROR: {type(error).__name__}: {error}")

print("\nPDF adapter testing completed.")
