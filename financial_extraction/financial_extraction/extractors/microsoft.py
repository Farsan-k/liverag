
from ..parsers.coordinates import group_words_by_y
from ..parsers.values import combine_amount
from ..normalization import normalize_label, canonical_metric
from .base import BaseBalanceSheetExtractor


class MicrosoftBalanceSheetExtractor(BaseBalanceSheetExtractor):
    """
    Microsoft FY2025 10-K coordinate parser.

    Defaults reproduce the supplied prototype's page and X-coordinate bands.
    Tune the bands if the source PDF changes.
    """

    company = "Microsoft Corporation"
    extraction_method = "pymupdf_coordinates"

    def __init__(
        self,
        pdf_path,
        page_number=50,
        years=("2025", "2024"),
        y_min=100,
        y_max=730,
        y_tolerance=3.0,
        label_max_x=430,
        year_2025_min_x=450,
        year_2025_max_x=510,
        year_2024_min_x=510,
        year_2024_max_x=580,
    ):
        super().__init__(pdf_path, page_number, years)

        self.y_min = y_min
        self.y_max = y_max
        self.y_tolerance = y_tolerance
        self.label_max_x = label_max_x
        self.year_2025_min_x = year_2025_min_x
        self.year_2025_max_x = year_2025_max_x
        self.year_2024_min_x = year_2024_min_x
        self.year_2024_max_x = year_2024_max_x

    def validate_page(self, page_text: str) -> None:
        """
        Validate the selected Microsoft balance sheet page.

        The FY2025 10-K uses the heading 'BALANCE SHEETS',
        not 'CONSOLIDATED BALANCE SHEETS'.
        """

        super().validate_page(page_text)

        if "BALANCE SHEETS" not in page_text.upper():
            raise ValueError(
                "Selected page does not look like Microsoft's balance sheet."
            )

    def extract_page(self, page):
        words = page.get_text("words")

        if not words:
            raise ValueError(
                "No selectable text found on the selected page."
            )

        rows = group_words_by_y(
            words,
            y_tolerance=self.y_tolerance,
            y_min=self.y_min,
            y_max=self.y_max,
        )

        records = []
        pending_label = None

        for row in rows:
            label_tokens = []
            v25_tokens = []
            v24_tokens = []

            for word in sorted(row["words"], key=lambda item: item["x"]):
                x = word["x"]
                token = word["text"].strip()

                if x < self.label_max_x:
                    label_tokens.append(token)

                elif (
                    self.year_2025_min_x
                    <= x
                    < self.year_2025_max_x
                ):
                    v25_tokens.append(token)

                elif (
                    self.year_2024_min_x
                    <= x
                    < self.year_2024_max_x
                ):
                    v24_tokens.append(token)

            label = " ".join(label_tokens).strip()

            value_2025 = combine_amount(v25_tokens)
            value_2024 = combine_amount(v24_tokens)

            has_values = (
                value_2025 is not None
                or value_2024 is not None
            )

            if not has_values:
                if label:
                    pending_label = {
                        "label": label,
                        "y": row["y"],
                    }
                continue

            raw_label = label

            if (
                pending_label
                and row["y"] - pending_label["y"] <= 15
                and normalize_label(label).startswith("and ")
            ):
                raw_label = (
                    pending_label["label"] + " " + label
                )

            pending_label = None

            normalized = normalize_label(raw_label)

            if normalized in {
                "assets",
                "current assets",
                "non-current assets",
                "liabilities and stockholders' equity",
                "liabilities and stockholders equity",
                "current liabilities",
                "non-current liabilities",
                "stockholders' equity",
                "stockholders equity",
                "commitments and contingencies",
            }:
                continue

            if normalized.startswith("june 30"):
                continue

            # Remove long share-count descriptions from the metric label,
            # while retaining the complete original source label.
            metric_label = (
                raw_label
                .split("–", 1)[0]
                .split(" - ", 1)[0]
                .strip()
            )

            metric = canonical_metric(metric_label)

            if not metric:
                continue

            records.append(
                self.make_record(
                    metric,
                    {
                        self.years[0]: value_2025,
                        self.years[1]: value_2024,
                    },
                    raw_label,
                    y=row["y"],
                    metadata={
                        "raw_metric_label": metric_label
                    },
                )
            )

        return records
