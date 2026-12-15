"""Validation for the cells of an incoming submission.

A submitted result is a list of cells, each ``{"id": <item id>, "val": "<json
array string>"}``. Older clients built that list by walking the whole browser
storage namespace, so whatever else a user's browser had stored under a
non-numeric key — extension configuration, a theme preference, a page title —
was submitted alongside the answers and landed in ``answers.choices_json``
under an item id of ``null``.

The clients now build the payload from the answer form's own item ids. This
module is the second line of defence, because old clients stay in browser
caches and nothing stops a crafted POST: a cell without an integer item id is
not an answer and never reaches the database.

Kept free of third-party imports so it can be exercised by
``tools/check_submission_cells.py`` without installing the app's dependencies.
"""

import re

# An item id as a string: ASCII digits only. str.isdigit() is true for "²" and
# for other scripts' digits, which int() then refuses, so it cannot be used here.
_ITEM_ID_PATTERN = re.compile(r"^[0-9]+$")


def coerce_item_id(value):
    """Return ``value`` as a catalogue item id, or ``None`` if it is not one.

    Accepts an integer or a string of ASCII digits. ``True``/``False`` are
    integers in Python but are never item ids, so they are refused explicitly.
    """
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, str):
        stripped = value.strip()
        if _ITEM_ID_PATTERN.match(stripped):
            return int(stripped)
    return None


def sanitize_cells(cells):
    """Split submitted cells into the answers to store and a count of the rest.

    Returns ``(kept, report)``. ``kept`` holds one normalised
    ``{"id": int, "val": str}`` per answer, in submission order. ``report``
    counts what was dropped, so a caller can log how much arrived without
    logging any of the dropped content itself — the whole point here is to keep
    foreign browser state out of both the database and the log.
    """
    kept = []
    report = {
        "received": 0,
        "kept": 0,
        "dropped_foreign": 0,
        "dropped_empty": 0,
    }

    if not isinstance(cells, list):
        return kept, report

    report["received"] = len(cells)

    for cell in cells:
        if not isinstance(cell, dict):
            report["dropped_foreign"] += 1
            continue

        item_id = coerce_item_id(cell.get("id"))
        if item_id is None or item_id <= 0:
            report["dropped_foreign"] += 1
            continue

        value = cell.get("val")
        if value is None:
            # An item the user never answered. Expected, and not foreign data.
            report["dropped_empty"] += 1
            continue
        if not isinstance(value, str):
            report["dropped_foreign"] += 1
            continue

        kept.append({"id": item_id, "val": value})

    report["kept"] = len(kept)
    return kept, report
