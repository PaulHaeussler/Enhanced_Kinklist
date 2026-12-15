#!/usr/bin/env python3
"""Self-check for submission_cells.sanitize_cells.

Runs on the standard library alone so CI can execute it without installing the
app's dependencies. The cases below are the shapes actually found in
answers.choices_json on 2026-09-20: cells whose id is null, and cells holding
browser state an older client swept out of localStorage on submit.
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from submission_cells import coerce_item_id, sanitize_cells  # noqa: E402


def check(label, condition):
    if not condition:
        raise AssertionError(label)


def main():
    # An ordinary submission survives untouched, ids normalised to integers.
    kept, report = sanitize_cells([
        {"id": 1001, "val": "[\"8\"]"},
        {"id": "1051", "val": "[\"2\",\"7\"]"},
        {"id": 1002, "val": "[\"0\",\"0\"]"},
    ])
    check("answers are kept in order", kept == [
        {"id": 1001, "val": "[\"8\"]"},
        {"id": 1051, "val": "[\"2\",\"7\"]"},
        {"id": 1002, "val": "[\"0\",\"0\"]"},
    ])
    check("nothing is reported dropped", report == {
        "received": 3, "kept": 3, "dropped_foreign": 0, "dropped_empty": 0,
    })

    # The measured defect: cells without an integer item id. A null id, a
    # missing id, a theme preference, an extension blob, a page title.
    kept, report = sanitize_cells([
        {"id": None, "val": "[]"},
        {"val": "[]"},
        {"id": "dark", "val": "dark"},
        {"id": "__darkreader__settings", "val": "{\"theme\":\"dark\"}"},
        {"id": "en-US", "val": "en-US"},
        {"id": "page_title", "val": "Enhanced Kinklist - Questions"},
        {"id": 1001, "val": "[\"8\"]"},
    ])
    check("only the answer is kept", kept == [{"id": 1001, "val": "[\"8\"]"}])
    check("the foreign cells are counted", report["dropped_foreign"] == 6)

    # An id that merely starts with digits is not an item id: an extension key
    # such as "1password_state" must not be stored as item 1.
    kept, _ = sanitize_cells([{"id": "1password_state", "val": "{}"}])
    check("a leading-digit key is not an item id", kept == [])

    # Booleans are ints in Python but are never item ids.
    check("True is not an item id", coerce_item_id(True) is None)
    check("a digit string is an item id", coerce_item_id(" 1001 ") == 1001)
    check("a float is not an item id", coerce_item_id(1001.0) is None)

    # A crafted id must be dropped, never raise: str.isdigit() is true for a
    # superscript and for other scripts' digits, and "--5".lstrip("-") looks
    # like a number, so a careless int() here would turn one bad cell into a
    # failed submission for the whole payload.
    for crafted in ["--5", "-5", "\u00b2", "\u0663", "1_001", "+5", "", " "]:
        check(f"crafted id {crafted!r} is refused", coerce_item_id(crafted) is None)
    kept, report = sanitize_cells([{"id": "--5", "val": "[]"}, {"id": 1001, "val": "[\"8\"]"}])
    check("a crafted id drops only its own cell", kept == [{"id": 1001, "val": "[\"8\"]"}])
    check("a crafted id is counted as foreign", report["dropped_foreign"] == 1)

    # Non-positive ids are refused; the catalogue starts at 1001.
    kept, report = sanitize_cells([{"id": 0, "val": "[]"}, {"id": -3, "val": "[]"}])
    check("non-positive ids are refused", kept == [] and report["dropped_foreign"] == 2)

    # An unanswered item is expected, and is not foreign data.
    kept, report = sanitize_cells([{"id": 1001, "val": None}])
    check("a null value is dropped as empty", kept == [])
    check("a null value is not counted as foreign", report["dropped_empty"] == 1)
    check("a null value leaves the foreign count at zero", report["dropped_foreign"] == 0)

    # A value that is not a string does not match the stored shape.
    kept, report = sanitize_cells([{"id": 1001, "val": {"theme": "dark"}}])
    check("a non-string value is refused", kept == [] and report["dropped_foreign"] == 1)

    # Junk in place of a cell, and junk in place of the list.
    kept, report = sanitize_cells(["dark", 7, None, {"id": 1001, "val": "[\"8\"]"}])
    check("non-dict cells are refused", kept == [{"id": 1001, "val": "[\"8\"]"}])
    check("non-dict cells are counted", report["dropped_foreign"] == 3)

    kept, report = sanitize_cells({"id": 1001})
    check("a non-list payload yields nothing", kept == [])
    check("a non-list payload reports nothing received", report["received"] == 0)

    print("submission_cells: all checks passed")


if __name__ == "__main__":
    main()
