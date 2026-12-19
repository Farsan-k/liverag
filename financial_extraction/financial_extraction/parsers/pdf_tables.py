
from dataclasses import dataclass

import pymupdf


@dataclass
class PDFTableRow:
    """A recovered row from a PDF financial table."""

    cells: list[str]
    page_number: int
    row_index: int
    bbox: tuple[float, float, float, float] | None = None


def _extract_cell_text(page, cell_bbox) -> str:
    """
    Recover original text from a table cell using word coordinates.

    This avoids relying on table.extract(), which may lose
    decimal points or merge adjacent tokens.
    """
    if cell_bbox is None:
        return ""

    rect = pymupdf.Rect(*cell_bbox)

    words = page.get_text(
        "words",
        clip=rect,
    )

    if not words:
        return ""

    words = sorted(
        words,
        key=lambda word: (word[1], word[0]),
    )

    lines = []
    current_line = []
    current_y = None
    y_tolerance = 3.0

    for word in words:
        x0, y0, _, _, text = word[:5]

        if current_y is None or abs(y0 - current_y) <= y_tolerance:
            current_line.append((x0, text))

            if current_y is None:
                current_y = y0
        else:
            current_line.sort(key=lambda item: item[0])
            lines.append(
                " ".join(text for _, text in current_line)
            )

            current_line = [(x0, text)]
            current_y = y0

    if current_line:
        current_line.sort(key=lambda item: item[0])
        lines.append(
            " ".join(text for _, text in current_line)
        )

    return "\n".join(lines).strip()


def extract_pdf_tables(page, page_number: int = 1) -> list[list[PDFTableRow]]:
    """
    Detect tables and recover their original cell text.

    Returns:
        A list of tables, each containing PDFTableRow objects.
    """
    detected = page.find_tables()

    extracted_tables = []

    for table in detected.tables:
        extracted_rows = []

        for row_index, row in enumerate(table.rows):
            cells = [
                _extract_cell_text(page, cell)
                for cell in row.cells
            ]

            # Ignore completely empty rows.
            if not any(cell.strip() for cell in cells):
                continue

            extracted_rows.append(
                PDFTableRow(
                    cells=cells,
                    page_number=page_number,
                    row_index=row_index,
                    bbox=tuple(row.bbox) if row.bbox else None,
                )
            )

        if extracted_rows:
            extracted_tables.append(extracted_rows)

    return extracted_tables
