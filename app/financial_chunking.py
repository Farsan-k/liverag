
import re


# Initial supported layout profile:
# Apple FY2026 consolidated balance sheet.
APPLE_FY2026_BALANCE_SHEET_PROFILE = {
    "value_column_start_x": 410.0,
    "second_column_start_x": 480.0,
    "y_tolerance": 2.0,
    "expected_year_count": 2,
}


def extract_coordinate_rows(page, y_tolerance=2.0):
    """Extract PDF words and group them into coordinate rows."""

    words = page.get_text("words")
    rows = []

    for word in words:
        x0, y0, x1, y1, text = word[:5]

        matched_row = None

        for row in rows:
            if abs(row["y"] - y0) <= y_tolerance:
                matched_row = row
                break

        if matched_row is None:
            matched_row = {
                "y": y0,
                "words": [],
            }
            rows.append(matched_row)

        matched_row["words"].append((x0, text))

    rows.sort(key=lambda row: row["y"])

    return rows


def split_coordinate_row(
    row,
    value_column_start_x,
    second_column_start_x,
):
    """Separate the label and two financial value columns."""

    left_words = []
    first_column = []
    second_column = []

    for x, text in sorted(row["words"], key=lambda item: item[0]):
        if x < value_column_start_x:
            left_words.append(text)
        elif x < second_column_start_x:
            first_column.append(text)
        else:
            second_column.append(text)

    return {
        "y": row["y"],
        "label": " ".join(left_words).strip(),
        "first_value": " ".join(first_column).strip(),
        "second_value": " ".join(second_column).strip(),
    }


def extract_fiscal_years(rows, profile):
    """Identify the two reporting years from coordinate rows."""

    years = []

    for row in rows:
        if row["y"] >= 120:
            continue

        for x, text in sorted(row["words"], key=lambda item: item[0]):
            if (
                x >= profile["value_column_start_x"]
                and re.fullmatch(r"20\d{2}", text)
            ):
                if text not in years:
                    years.append(text)

    if len(years) != profile["expected_year_count"]:
        raise ValueError(
            f"Expected {profile['expected_year_count']} fiscal years, "
            f"found: {years}"
        )

    return years


def find_marker(rows, marker):
    """Find a financial statement section marker."""

    marker = marker.casefold()

    for index, row in enumerate(rows):
        if row["label"].casefold().startswith(marker):
            return index

    raise ValueError(
        f"Financial statement section not found: {marker}"
    )


def create_balance_sheet_section_ranges(rows):
    """Identify the four balance-sheet sections."""

    current_assets_start = find_marker(rows, "Current assets:")
    non_current_assets_start = find_marker(rows, "Non-current assets:")
    liabilities_start = find_marker(rows, "Current liabilities:")
    equity_start = find_marker(rows, "Shareholders’ equity:")

    balance_sheet_end = find_marker(
        rows,
        "LIABILITIES AND SHAREHOLDERS",
    )

    return {
        "Current Assets": (
            current_assets_start,
            non_current_assets_start,
        ),
        "Non-current Assets": (
            non_current_assets_start,
            balance_sheet_end,
        ),
        "Liabilities": (
            liabilities_start,
            equity_start,
        ),
        "Shareholders' Equity": (
            equity_start,
            len(rows),
        ),
    }


def merge_wrapped_labels(section_rows):
    """Merge labels split across coordinate rows."""

    merged_rows = []
    index = 0

    while index < len(section_rows):
        current = section_rows[index]

        label = current["label"]
        first_value = current["first_value"]
        second_value = current["second_value"]

        has_values = bool(first_value or second_value)

        if (
            not has_values
            and label
            and not label.endswith(":")
            and index + 1 < len(section_rows)
        ):
            following = section_rows[index + 1]

            following_has_values = bool(
                following["first_value"]
                or following["second_value"]
            )

            if following_has_values:
                label = (
                    label + " " + following["label"]
                ).strip()

                first_value = following["first_value"]
                second_value = following["second_value"]

                index += 1

        merged_rows.append({
            "label": label,
            "first_value": first_value,
            "second_value": second_value,
        })

        index += 1

    return merged_rows


def build_financial_chunk(
    company,
    statement_title,
    unit,
    fiscal_years,
    section_name,
    section_rows,
):
    """Build a self-contained financial statement chunk."""

    header = [
        company,
        statement_title,
        unit,
        (
            f"Fiscal years: "
            f"FY{fiscal_years[0]} | FY{fiscal_years[1]}"
        ),
        f"Section: {section_name}",
        "",
    ]

    financial_rows = []

    for row in section_rows:
        label = row["label"]
        first_value = row["first_value"]
        second_value = row["second_value"]

        if not (label or first_value or second_value):
            continue

        if label.casefold().startswith(
            ("see accompanying", "apple inc.")
        ):
            break

        if first_value or second_value:
            financial_rows.append(
                f"{label} | "
                f"FY{fiscal_years[0]}: {first_value} | "
                f"FY{fiscal_years[1]}: {second_value}"
            )
        else:
            financial_rows.append(label)

    return "\n".join(header + financial_rows)


def create_balance_sheet_chunks(
    page,
    page_number,
    profile=None,
):
    """
    Generate section-aware balance-sheet chunks.

    Returns dictionaries compatible with the existing
    DocumentChunk storage structure.
    """

    profile = (
        profile or APPLE_FY2026_BALANCE_SHEET_PROFILE
    )

    raw_rows = extract_coordinate_rows(
        page,
        y_tolerance=profile["y_tolerance"],
    )

    fiscal_years = extract_fiscal_years(raw_rows, profile)

    parsed_rows = [
        split_coordinate_row(
            row,
            value_column_start_x=profile["value_column_start_x"],
            second_column_start_x=profile["second_column_start_x"],
        )
        for row in raw_rows
    ]

    section_ranges = create_balance_sheet_section_ranges(
        parsed_rows
    )

    page_lines = [
        line.strip()
        for line in page.get_text("text").splitlines()
        if line.strip()
    ]

    if len(page_lines) < 3:
        raise ValueError(
            "Insufficient PDF header information for balance sheet."
        )

    company = page_lines[0]
    statement_title = page_lines[1]
    unit = page_lines[2]

    chunks = []

    for section_name, (start, end) in section_ranges.items():
        section_rows = merge_wrapped_labels(
            parsed_rows[start:end]
        )

        chunk_text = build_financial_chunk(
            company=company,
            statement_title=statement_title,
            unit=unit,
            fiscal_years=fiscal_years,
            section_name=section_name,
            section_rows=section_rows,
        )

        if not chunk_text.strip():
            raise ValueError(
                f"Empty financial chunk: {section_name}"
            )

        chunks.append({
            "page_number": page_number,
            "text": chunk_text,
            "statement_type": "balance_sheet",
            "section": section_name,
            "fiscal_years": fiscal_years,
        })

    if len(chunks) != 4:
        raise ValueError(
            f"Expected four balance-sheet chunks, got {len(chunks)}."
        )

    return chunks




def is_supported_balance_sheet_page(page_text):
    """
    Check whether extracted PDF text contains the expected
    Apple-style consolidated balance-sheet markers.

    Returns False for ordinary or unsupported PDF pages.
    """

    if not page_text or not page_text.strip():
        return False

    normalized = " ".join(page_text.casefold().split())

    required_markers = [
        "consolidated balance sheets",
        "current assets:",
        "non-current assets:",
        "current liabilities:",
        "shareholders’ equity:",
        "liabilities and shareholders",
    ]

    return all(
        marker in normalized
        for marker in required_markers
    )



def find_balance_sheet_pages(pages):
    """
    Identify supported balance-sheet pages in extracted PDF text.

    Returns the original page dictionaries for detected pages.
    """

    detected_pages = []

    for page in pages:
        page_text = page.get("text", "")

        if is_supported_balance_sheet_page(page_text):
            detected_pages.append(page)

    return detected_pages




def create_balance_sheet_chunks_from_pdf(
    pdf_path,
    extracted_pages,
    profile=None,
):
    """
    Detect balance-sheet pages using extracted text,
    then generate coordinate-based financial chunks
    from the corresponding original PDF pages.
    """

    import pymupdf

    detected_pages = find_balance_sheet_pages(
        extracted_pages
    )

    if not detected_pages:
        return []

    generated_chunks = []

    with pymupdf.open(pdf_path) as pdf:

        for extracted_page in detected_pages:
            page_number = extracted_page["page_number"]

            if not 1 <= page_number <= len(pdf):
                raise ValueError(
                    f"Invalid PDF page number: {page_number}"
                )

            pdf_page = pdf[page_number - 1]

            page_chunks = create_balance_sheet_chunks(
                page=pdf_page,
                page_number=page_number,
                profile=profile,
            )

            generated_chunks.extend(page_chunks)

    return generated_chunks



def create_financial_pdf_chunks(pdf_path, pages, document_id):
    """
    Combine structured balance-sheet chunks with generic PDF chunks.

    Supported balance-sheet pages receive four section-aware chunks.
    All other pages use the existing generic PDF page chunker.

    Returns chunks compatible with the DocumentChunk database model.
    """

    from app.chunking import create_pdf_page_chunks

    detected_pages = find_balance_sheet_pages(pages)

    detected_page_numbers = {
        page["page_number"]
        for page in detected_pages
    }

    structured_chunks = {}

    if detected_page_numbers:
        generated_chunks = create_balance_sheet_chunks_from_pdf(
            pdf_path=pdf_path,
            extracted_pages=pages,
        )

        for chunk in generated_chunks:
            page_number = chunk["page_number"]

            structured_chunks.setdefault(
                page_number,
                [],
            ).append(chunk)

    final_chunks = []

    for page in pages:
        page_number = page["page_number"]

        if page_number in detected_page_numbers:
            page_chunks = structured_chunks.get(page_number, [])

            if not page_chunks:
                raise ValueError(
                    f"No structured chunks generated for "
                    f"balance-sheet page {page_number}."
                )

            for chunk in page_chunks:
                final_chunks.append({
                    "document_id": document_id,
                    "chunk_index": len(final_chunks),
                    "page_number": page_number,
                    "text": chunk["text"],
                })

        else:
            generic_chunks = create_pdf_page_chunks(
                pages=[page],
                document_id=document_id,
            )

            for chunk in generic_chunks:
                final_chunks.append({
                    "document_id": document_id,
                    "chunk_index": len(final_chunks),
                    "page_number": chunk["page_number"],
                    "text": chunk["text"],
                })

    return final_chunks
