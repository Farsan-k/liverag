def group_words_by_y(words, y_tolerance=3.0, y_min=None, y_max=None):
    """
    Group PyMuPDF words by their top Y coordinate.
    PyMuPDF word tuples begin (x0, y0, x1, y1, text, ...).
    """
    rows = []
    for word in sorted(words, key=lambda item: (item[1], item[0])):
        x0, y0, x1, y1, text = word[:5]

        if y_min is not None and y0 < y_min:
            continue
        if y_max is not None and y0 > y_max:
            continue

        target = next(
            (row for row in rows if abs(row["y"] - y0) <= y_tolerance),
            None,
        )
        if target is None:
            target = {"y": y0, "words": []}
            rows.append(target)

        target["words"].append({"x": x0, "text": text})

    return sorted(rows, key=lambda row: row["y"])
