import re


def normalize_label(label: str) -> str:
    """Normalize typography and punctuation without discarding label meaning."""
    text = (label or "").lower().strip()
    text = (
        text.replace("’", "'")
        .replace("‘", "'")
        .replace("“", '"')
        .replace("”", '"')
        .replace("–", "-")
        .replace("—", "-")
        .replace("$", "")
    )
    text = re.sub(r"\s+", " ", text)
    return text.strip().rstrip(":").strip()


def canonical_metric(label: str) -> str:
    """
    Conservative cross-company metric normalization.
    Company-specific adapters should resolve ambiguous labels before calling this.
    """
    normalized = normalize_label(label)

    aliases = {
        "total stockholders' equity": "Total shareholders' equity",
        "total stockholders equity": "Total shareholders' equity",
        "total shareholders' equity": "Total shareholders' equity",
        "total shareholders equity": "Total shareholders' equity",
        "property, plant and equipment, net": "Property, plant and equipment, net",
        "property and equipment, net": "Property, plant and equipment, net",
        "cash and cash equivalents": "Cash and cash equivalents",
        "accounts receivable, net": "Accounts receivable, net",
        "inventories": "Inventories",
        "total assets": "Total assets",
        "total liabilities": "Total liabilities",
        "total current assets": "Total current assets",
        "total current liabilities": "Total current liabilities",
        "total non-current assets": "Total non-current assets",
        "total non-current liabilities": "Total non-current liabilities",
    }
    return aliases.get(normalized, (label or "").strip().rstrip(":"))
