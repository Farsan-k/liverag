from ..parsers.values import parse_financial_value
from ..normalization import normalize_label
from ..extractors.base import BaseBalanceSheetExtractor


class AppleBalanceSheetExtractor(BaseBalanceSheetExtractor):
    """Apple FY2025 10-K parser based on the validated coordinate prototype."""
    company = "Apple Inc."
    extraction_method = "pymupdf_vertical_coordinate_rows"

    def __init__(
        self,
        pdf_path,
        page_number=33,
        years=("2025", "2024"),
        value_x_min=450,
        y_tolerance=2.0,
    ):
        super().__init__(pdf_path, page_number, years)
        self.value_x_min = value_x_min
        self.y_tolerance = y_tolerance

    def validate_page(self, page_text):
        super().validate_page(page_text)
        if "Apple Inc." not in page_text or "CONSOLIDATED BALANCE SHEETS" not in page_text:
            raise ValueError("Selected page is not Apple's consolidated balance sheet.")

    def _rows(self, page):
        words = sorted(page.get_text("words"), key=lambda word: (word[1], word[0]))
        grouped = []

        for word in words:
            x0, y0, x1, y1, text = word[:5]
            row = next((r for r in grouped if abs(r["y"] - y0) <= self.y_tolerance), None)
            if row is None:
                row = {"y": y0, "labels": [], "values": []}
                grouped.append(row)

            if x0 < self.value_x_min:
                row["labels"].append((x0, text))
            else:
                row["values"].append((x0, text))

        result = []
        for row in sorted(grouped, key=lambda item: item["y"]):
            label = " ".join(t for _, t in sorted(row["labels"])).strip()
            value_tokens = [t for _, t in sorted(row["values"])]
            values = [
                parsed for token in value_tokens
                if (parsed := parse_financial_value(token)) is not None
            ]
            result.append({"y": row["y"], "label": label, "values": values})
        return result

    @staticmethod
    def _metric(label, section):
        n = normalize_label(label)

        # Specific compound label must precede "total liabilities".
        if n.startswith("total liabilities and shareholders"):
            return "Total liabilities and shareholders' equity"
        if n.startswith("total assets"):
            return "Total assets"
        if n == "total liabilities":
            return "Total liabilities"

        simple = {
            "cash and cash equivalents": "Cash and cash equivalents",
            "accounts receivable, net": "Accounts receivable, net",
            "vendor non-trade receivables": "Vendor non-trade receivables",
            "inventories": "Inventories",
            "other current assets": "Other current assets",
            "total current assets": "Total current assets",
            "property, plant and equipment, net": "Property, plant and equipment, net",
            "other non-current assets": "Other non-current assets",
            "total non-current assets": "Total non-current assets",
            "accounts payable": "Accounts payable",
            "other current liabilities": "Other current liabilities",
            "deferred revenue": "Deferred revenue",
            "commercial paper": "Commercial paper",
            "total current liabilities": "Total current liabilities",
            "other non-current liabilities": "Other non-current liabilities",
            "total non-current liabilities": "Total non-current liabilities",
            "accumulated deficit": "Accumulated deficit",
            "accumulated other comprehensive loss": "Accumulated other comprehensive loss",
            "total shareholders' equity": "Total shareholders' equity",
        }
        if n in simple:
            return simple[n]

        if n == "marketable securities":
            return {
                "current_assets": "Marketable securities (current)",
                "non_current_assets": "Marketable securities (non-current)",
            }.get(section)

        if n == "term debt":
            return {
                "current_liabilities": "Term debt (current)",
                "non_current_liabilities": "Term debt (non-current)",
            }.get(section)

        if n.startswith("common stock and additional paid-in capital"):
            return "Common stock and additional paid-in capital"

        return None

    def extract_page(self, page):
        records = []
        section = None
        pending_common_stock = False

        section_map = {
            "current assets": "current_assets",
            "non-current assets": "non_current_assets",
            "current liabilities": "current_liabilities",
            "non-current liabilities": "non_current_liabilities",
            "shareholders' equity": "shareholders_equity",
        }

        for row in self._rows(page):
            label = row["label"]
            values = row["values"]
            normalized = normalize_label(label)

            if normalized in section_map:
                section = section_map[normalized]
                continue

            if normalized.startswith("common stock and additional paid-in capital"):
                if len(values) == 2:
                    records.append(self.make_record(
                        "Common stock and additional paid-in capital",
                        {self.years[0]: values[0], self.years[1]: values[1]},
                        label, row["y"],
                    ))
                    pending_common_stock = False
                else:
                    pending_common_stock = True
                continue

            if pending_common_stock and len(values) == 2:
                records.append(self.make_record(
                    "Common stock and additional paid-in capital",
                    {self.years[0]: values[0], self.years[1]: values[1]},
                    label, row["y"],
                ))
                pending_common_stock = False
                continue

            if len(values) != 2:
                continue

            metric = self._metric(label, section)
            if not metric:
                continue

            records.append(self.make_record(
                metric,
                {self.years[0]: values[0], self.years[1]: values[1]},
                label,
                row["y"],
            ))

        return records
