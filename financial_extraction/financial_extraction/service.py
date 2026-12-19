
from .registry import get_extractor
from .validators.balance_sheet import validate_balance_sheet
from .validators.generic import validate_generic_financials


SPECIALIST_COMPANIES = {
    "apple",
    "apple inc.",
    "aapl",
    "microsoft",
    "microsoft corporation",
    "msft",
}


def extract_and_validate(
    company,
    pdf_path,
    page_number=None,
    years=("2025", "2024"),
    **extractor_options,
):
    options = dict(extractor_options)

    if page_number is not None:
        options["page_number"] = page_number

    options["years"] = years

    # Select the appropriate extractor.
    extractor = get_extractor(
        company,
        pdf_path,
        **options,
    )

    # Extract financial records.
    result = extractor.extract()

    # Use specialist validation for Apple and Microsoft.
    company_key = (company or "").strip().lower()

    if company_key in SPECIALIST_COMPANIES:
        report = validate_balance_sheet(
            result.records,
            result.years,
            profile=company,
        )

    # Use generic validation for other companies.
    else:
        report = validate_generic_financials(
            result.records,
            result.years,
        )

    return result, report
