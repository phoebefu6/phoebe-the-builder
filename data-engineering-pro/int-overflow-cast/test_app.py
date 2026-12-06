"""Streamlit app renders, widgets addressed by label (no index-based set_value)."""

from __future__ import annotations

from streamlit.testing.v1 import AppTest


def by_label(widgets, label):
    found = [w for w in widgets if w.label == label]
    assert len(found) == 1, label
    return found[0]


def test_default_store_shows_numpy_wrap_and_pyarrow_error() -> None:
    at = AppTest.from_file("app.py", default_timeout=90).run()
    assert not at.exception
    df = at.dataframe[0].value
    got = dict(zip(df["tool"], df["outcome"]))
    assert got["numpy"] == "wrap" and got["pyarrow"] == "error" and got["Python int"] == "exact"


def test_polars_sum_wraps_in_the_app() -> None:
    at = AppTest.from_file("app.py", default_timeout=90).run()
    by_label(at.text_input, "Value").set_value("1073741824")
    by_label(at.selectbox, "Operation").set_value("sum of three copies").run()
    assert not at.exception
    got = dict(zip(at.dataframe[0].value["tool"], at.dataframe[0].value["outcome"]))
    assert got["polars"] == "wrap" and got["numpy"] == "exact" and got["DuckDB"] == "exact"
