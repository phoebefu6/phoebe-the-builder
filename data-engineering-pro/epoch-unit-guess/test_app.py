"""Streamlit app renders, widgets addressed by label (no index-based set_value)."""

from __future__ import annotations

from streamlit.testing.v1 import AppTest


def by_label(widgets, label):
    found = [w for w in widgets if w.label == label]
    assert len(found) == 1, label
    return found[0]


def rules(at):
    df = at.dataframe[1].value
    assert "rule" in df.columns
    return dict(zip(df["rule"], df["reads it as"]))


def test_default_ms_value_is_read_as_2026_by_the_rules() -> None:
    at = AppTest.from_file("app.py", default_timeout=90).run()
    assert not at.exception
    got = rules(at)
    assert got["magnitude"] == "2026-12-08 00:00:00" and got["SQLite 'auto'"].startswith("refused")


def test_a_1971_birth_date_in_ms_splits_the_rules() -> None:
    at = AppTest.from_file("app.py", default_timeout=90).run()
    by_label(at.text_input, "Epoch integer").set_value("45792000000").run()  # 1971-06-15 in ms
    assert not at.exception
    got = rules(at)
    assert got["digit count"] == "1971-06-15 00:00:00" and got["magnitude"] == "3421-02-03 00:00:00"
    assert at.metric[0].value == "2"


def test_not_a_number_shows_an_error_and_no_table() -> None:
    at = AppTest.from_file("app.py", default_timeout=90).run()
    by_label(at.text_input, "Epoch integer").set_value("yesterday").run()
    assert not at.exception and len(at.error) == 1 and len(at.dataframe) == 0
