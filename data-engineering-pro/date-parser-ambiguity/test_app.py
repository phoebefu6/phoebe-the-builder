"""Streamlit app renders, widgets addressed by label (no index-based set_value)."""

from __future__ import annotations

from streamlit.testing.v1 import AppTest


def by_label(widgets, label):
    found = [w for w in widgets if w.label == label]
    assert len(found) == 1, label
    return found[0]


def table(at):
    df = at.dataframe[0].value
    return dict(zip(df["reader"], df["decided"]))


def test_default_string_splits_month_first_and_day_first() -> None:
    at = AppTest.from_file("app.py", default_timeout=90).run()
    assert not at.exception
    got = table(at)
    assert got["dateutil"] == "MDY" and got["polars"] == "DMY" and got["date.fromisoformat"] == "error"


def test_iso_string_is_flipped_by_dayfirst() -> None:
    at = AppTest.from_file("app.py", default_timeout=90).run()
    by_label(at.text_input, "Date string").set_value("2026-03-04").run()
    assert not at.exception
    got = table(at)
    assert got["dateutil"] == "as written" and got["dateutil dayfirst=True"] == "misread"


def test_unknown_string_still_renders() -> None:
    at = AppTest.from_file("app.py", default_timeout=90).run()
    by_label(at.text_input, "Date string").set_value("Tuesday").run()
    assert not at.exception
    assert table(at)["date.fromisoformat"] == "error"
