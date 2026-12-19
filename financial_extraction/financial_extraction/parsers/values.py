
import re
from decimal import Decimal, InvalidOperation


_NUMBER_PATTERN = re.compile(
    r"(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?"
)


def parse_financial_value(value_text: str | None) -> Decimal | None:
    if value_text is None:
        return None

    text = str(value_text).strip()

    if not text:
        return None

    text = text.replace("$", "").replace(" ", "")

    negative = False

    if text.startswith("(") and text.endswith(")"):
        negative = True
        text = text[1:-1]
    elif text.startswith("-"):
        negative = True
        text = text[1:]

    if not _NUMBER_PATTERN.fullmatch(text):
        return None

    try:
        number = Decimal(text.replace(",", ""))
    except InvalidOperation:
        return None

    if not number.is_finite():
        return None

    return -number if negative else number


def combine_amount(tokens: list[str]) -> Decimal | None:
    if not tokens:
        return None

    return parse_financial_value("".join(str(token) for token in tokens))
