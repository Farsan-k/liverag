import pytest

from app.graph.nodes import _format_decimal


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("100.00", "100"),
        ("500.00", "500"),
        ("1200.00", "1,200"),
        ("1234.5678", "1,234.5678"),
        ("0.0000", "0"),
        ("-1200.50", "-1,200.5"),
        ("1234.56789", "1,234.5679"),
        ("999.99999", "1,000"),
    ],
)
def test_format_decimal(value, expected):
    assert _format_decimal(value) == expected


def test_format_decimal_respects_decimal_places():
    assert _format_decimal("1234.56789", decimal_places=2) == "1,234.57"


def test_format_decimal_preserves_integer_zeroes():
    assert _format_decimal("1000", decimal_places=4) == "1,000"
