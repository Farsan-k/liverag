# Cross-Company Financial Statement Extraction

A reusable Python framework built from the validated Microsoft FY2025 and Apple FY2025 balance-sheet prototypes.

## Important design decision

The two filings use different page layouts and coordinate systems. This framework therefore shares:
- Financial value parsing
- Normalization and canonical record schema
- Validation
- Extraction service and company registry

It keeps layout-specific parsing in separate company adapters. This is safer than forcing both PDFs through one set of X-coordinate assumptions.

## Project structure

```text
financial_extraction/
├── financial_extraction/
│   ├── extractors/
│   │   ├── base.py
│   │   ├── microsoft.py
│   │   └── apple.py
│   ├── parsers/
│   │   ├── coordinates.py
│   │   └── values.py
│   ├── validators/
│   │   └── balance_sheet.py
│   ├── models.py
│   ├── normalization.py
│   ├── registry.py
│   └── service.py
├── tests/
├── requirements.txt
└── README.md
```

## Setup

Run from the folder containing `requirements.txt`:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

## Use Microsoft

The supplied prototype uses PDF page index 50 (printed PDF page 51).

```python
from financial_extraction.service import extract_and_validate

result, report = extract_and_validate(
    company="Microsoft",
    pdf_path="test_documents/MSFT_FY25q4_10K.pdf",
    page_number=50,
    years=("2025", "2024"),
)

print(result.company, len(result.records))
print(report.summary())
for check in report.checks:
    print(check)
```

## Use Apple

The supplied prototype uses PDF page index 33 (printed PDF page 34).

```python
from financial_extraction.service import extract_and_validate

result, report = extract_and_validate(
    company="Apple",
    pdf_path="test_documents/APPLE_FY25_10K.pdf",
    page_number=33,
    years=("2025", "2024"),
)

print(result.company, len(result.records))
print(report.summary())
for check in report.checks:
    print(check)
```

## Run unit tests

```powershell
python -m unittest discover -s tests -v
```

These unit tests cover value parsing and validation behavior. They do not replace running the adapters against the actual source PDFs.

## Coordinate calibration

The Microsoft adapter intentionally preserves the coordinate bands from the supplied prototype:
- Label: X < 430
- 2025 values: 450 <= X < 510
- 2024 values: 510 <= X < 580
- Y range: 100–730
- Y tolerance: 3 points

The Apple adapter preserves its validated coordinate split:
- Label: X < 450
- Values: X >= 450
- Y tolerance: 2 points

If the filing PDF or page changes, inspect word coordinates and recalibrate. Do not assume these bands work for other companies.

## Current limitations / next engineering work

1. Microsoft and Apple adapters currently target the supplied FY2025 balance-sheet layouts and two years.
2. The validator uses a common component checklist based on the Apple prototype. Some Microsoft labels or components may differ and need an explicit mapping/validation profile.
3. The generic extractor is intentionally not implemented as a guessed parser. A new company should first be layout-profiled, then receive an adapter or a validated table-based strategy.
4. PDF text extraction assumes selectable text. Scanned PDFs need OCR and confidence tracking.
5. Production integration should preserve source page, source label, coordinates, currency, unit, extraction method, and validation report.
6. The adapter outputs must be compared with the existing prototype outputs before the framework replaces either prototype.

## Data model

Every extracted item uses a consistent `FinancialRecord`:
- company
- metric
- values by fiscal year
- source_label
- page_number
- currency and unit
- source_file
- extraction_method
- y_coordinate
- metadata

This provides a stable boundary for later conversion into LiveRAG's database models.
