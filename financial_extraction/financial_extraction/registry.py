
from .extractors import (
    MicrosoftBalanceSheetExtractor,
    AppleBalanceSheetExtractor,
    GenericFinancialPDFExtractor,
)


def get_extractor(company: str | None, pdf_path, **kwargs):
    key = (company or "").strip().lower()

    # Preserve the existing Microsoft specialist extractor.
    if key in {
        "microsoft",
        "microsoft corporation",
        "msft",
    }:
        return MicrosoftBalanceSheetExtractor(pdf_path, **kwargs)

    # Preserve the existing Apple specialist extractor.
    if key in {
        "apple",
        "apple inc.",
        "aapl",
    }:
        return AppleBalanceSheetExtractor(pdf_path, **kwargs)

    # Use generic extraction for all other companies.
    return GenericFinancialPDFExtractor(
        pdf_path,
        company=company,
        **kwargs,
    )
