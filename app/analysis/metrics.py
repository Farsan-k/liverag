
import re
from typing import Final


# Canonical metric names and their explicitly supported aliases.
# Avoid broad aliases that could map unrelated financial concepts.
METRIC_ALIASES: Final[dict[str, tuple[str, ...]]] = {
    "Revenue": (
        "revenue",
        "revenues",
        "total revenue",
        "net revenue",
        "total revenues",
        "net sales",
        "sales revenue",
    ),
    "Net Income": (
        "net income",
        "net profit",
        "profit after tax",
        "profit for the year",
        "profit for the period",
    ),
    "Gross Profit": (
        "gross profit",
        "gross income",
    ),
    "Operating Income": (
        "operating income",
        "income from operations",
        "operating profit",
        "profit from operations",
    ),
    "Operating Expenses": (
        "operating expenses",
        "total operating expenses",
    ),
    "Cost of Revenue": (
        "cost of revenue",
        "cost of revenues",
        "cost of sales",
        "cost of goods sold",
        "cost of goods and services sold",
        "costofgoodsandservicessold",
        "cogs",
    ),
    "Earnings Per Share": (
        "earnings per share",
        "basic earnings per share",
        "diluted earnings per share",
        "eps",
    ),
    "Operating Cash Flow": (
        "operating cash flow",
        "cash flow from operating activities",
        "net cash provided by operating activities",
    ),
    "Investing Cash Flow": (
        "investing cash flow",
        "cash flow from investing activities",
        "net cash provided by used in investing activities",
        "netcashprovidedbyusedininvestingactivities",
    ),
    "Financing Cash Flow": (
        "financing cash flow",
        "cash flow from financing activities",
        "net cash provided by used in financing activities",
        "netcashprovidedbyusedinfinancingactivities",
    ),
    "Capital Expenditure": (
        "capital expenditure",
        "capital expenditures",
        "capital expenditure purchases",
        "capex",
    ),
    "Free Cash Flow": (
        "free cash flow",
        "fcf",
    ),
    "Total Assets": (
        "total assets",
        "assets",
    ),
    "Current Assets": (
        "current assets",
        "total current assets",
        "assetscurrent",
    ),
    "Non-current Assets": (
        "non-current assets",
        "noncurrent assets",
        "total non-current assets",
        "assetsnoncurrent",
    ),
    "Total Liabilities": (
        "total liabilities",
        "liabilities",
    ),
    "Current Liabilities": (
        "current liabilities",
        "total current liabilities",
        "liabilitiescurrent",
    ),
    "Non-current Liabilities": (
        "non-current liabilities",
        "noncurrent liabilities",
        "total non-current liabilities",
        "liabilitiesnoncurrent",
    ),
    "Total Equity": (
        "total equity",
        "total shareholders equity",
        "total stockholders equity",
        "shareholders equity",
        "stockholders equity",
        "stockholdersequity",
    ),
    "Working Capital": (
        "working capital",
        "net working capital",
    ),
    "Inventory": (
        "inventory",
        "inventories",
        "inventorynet",
    ),
    "Accounts Receivable": (
        "accounts receivable",
        "accountsreceivablenetcurrent",
    ),
    "Long-Term Debt": (
        "long-term debt",
        "long term debt",
        "longtermdebtnoncurrent",
        "term debt (non-current)",
    ),
    "Short-Term Debt": (
        "short-term debt",
        "short term debt",
        "longtermdebtcurrent",
        "shorttermborrowings",
        "term debt (current)",
    ),
    "Total Debt": (
        "total debt",
        "debt",
    ),
    "Cash and Cash Equivalents": (
        "cash and cash equivalents",
        "cash equivalents",
        "cash and short term investments",
    ),
    "Research and Development Expenses": (
        "research and development expenses",
        "research and development",
        "r&d expenses",
    ),
    "Gross Profit Margin": (
        "gross profit margin",
        "gross margin",
    ),
    "Operating Profit Margin": (
        "operating profit margin",
        "operating margin",
    ),
    "Net Profit Margin": (
        "net profit margin",
        "net margin",
        "profit margin",
    ),
    "Current Ratio": (
        "current ratio",
    ),
    "Quick Ratio": (
        "quick ratio",
        "acid test ratio",
    ),
    "Debt to Equity Ratio": (
        "debt to equity ratio",
        "debt-to-equity ratio",
        "debt to equity",
    ),
    "Return on Assets": (
        "return on assets",
        "roa",
    ),
    "Return on Equity": (
        "return on equity",
        "roe",
    ),
}



# Explicit SEC XBRL concept mappings.
# Unknown concepts are preserved rather than guessed.

XBRL_METRIC_ALIASES: Final[dict[str, str]] = {
    # Revenue
    "RevenueFromContractWithCustomerExcludingAssessedTax": "Revenue",
    "Revenues": "Revenue",
    "SalesRevenueNet": "Revenue",

    # Profitability
    "NetIncomeLoss": "Net Income",
    "ProfitLoss": "Net Income",
    "GrossProfit": "Gross Profit",
    "OperatingIncomeLoss": "Operating Income",
    "OperatingExpenses": "Operating Expenses",
    "CostOfRevenue": "Cost of Revenue",
    "CostOfGoodsAndServicesSold": "Cost of Revenue",

    # Earnings per share
    "EarningsPerShareBasic": "Basic Earnings Per Share",
    "EarningsPerShareDiluted": "Diluted Earnings Per Share",

    # Cash flow
    "NetCashProvidedByUsedInOperatingActivities": "Operating Cash Flow",
    "NetCashProvidedByUsedInInvestingActivities": "Investing Cash Flow",
    "NetCashProvidedByUsedInFinancingActivities": "Financing Cash Flow",
    "PaymentsToAcquirePropertyPlantAndEquipment": "Capital Expenditure",

    # Balance sheet
    "Assets": "Total Assets",
    "AssetsCurrent": "Current Assets",
    "AssetsNoncurrent": "Non-current Assets",
    "Liabilities": "Total Liabilities",
    "LiabilitiesCurrent": "Current Liabilities",
    "LiabilitiesNoncurrent": "Non-current Liabilities",
    "StockholdersEquity": "Total Equity",
    "CashAndCashEquivalentsAtCarryingValue": "Cash and Cash Equivalents",
    "InventoryNet": "Inventory",
    "AccountsReceivableNetCurrent": "Accounts Receivable",
    "LongTermDebtNoncurrent": "Long-Term Debt",
    "LongTermDebtCurrent": "Short-Term Debt",
    "ShortTermBorrowings": "Short-Term Debt",

    # Research and development
    "ResearchAndDevelopmentExpense": "Research and Development Expenses",
}


def get_xbrl_metric_label(concept: str) -> str:
    """
    Normalize an explicitly supported XBRL concept.

    Namespace prefixes such as 'us-gaap:' are removed.
    Unknown concepts are preserved.
    """

    if not isinstance(concept, str):
        raise TypeError("XBRL concept must be a string.")

    concept = concept.strip()

    if not concept:
        return concept

    local_name = concept.rsplit(":", 1)[-1]

    return XBRL_METRIC_ALIASES.get(local_name, concept)

def normalize_metric_label(label: str) -> str | None:
    """
    Normalize a known financial metric label.

    Returns:
        Canonical metric name if an explicit alias matches.
        None if the label is unknown or empty.

    Unknown labels are not guessed or automatically mapped.
    """

    if not isinstance(label, str):
        raise TypeError("Metric label must be a string.")

    normalized = label.strip().lower()

    if not normalized:
        return None

    # Normalize whitespace and common punctuation.
    normalized = re.sub(r"\s+", " ", normalized)
    normalized = normalized.replace("_", " ")
    normalized = re.sub(r"\s+", " ", normalized)

    # Build exact alias lookup.
    for canonical_name, aliases in METRIC_ALIASES.items():
        all_names = (canonical_name.lower(), *aliases)

        if normalized in all_names:
            return canonical_name

    return None


def get_metric_label(label: str) -> str:
    """
    Return the canonical metric name when recognized.
    Preserve unknown labels instead of guessing.
    """

    normalized = normalize_metric_label(label)

    if normalized is not None:
        return normalized

    return label.strip()


def get_metric_query_variants(label: str) -> list[str]:
    """
    Return all known database metric names (canonical, aliases, and XBRL
    concept names) that map to the given metric label.
    """
    canonical = get_metric_label(label)
    variants: list[str] = [canonical]

    if label.strip() and label.strip() not in variants:
        variants.append(label.strip())

    for alias in METRIC_ALIASES.get(canonical, ()):
        if alias not in variants:
            variants.append(alias)

    for xbrl_name, target_canonical in XBRL_METRIC_ALIASES.items():
        if target_canonical == canonical and xbrl_name not in variants:
            variants.append(xbrl_name)

    return variants