"""Streamlit app renders, widgets addressed by key (no index-based set_value)."""

from __future__ import annotations

from streamlit.testing.v1 import AppTest


def test_app_runs_and_filters_layouts() -> None:
    at = AppTest.from_file("app.py", default_timeout=300).run()
    assert not at.exception
    assert len(at.dataframe[0].value) == 18
    at.multiselect(key="layouts").set_value(["4,096 files"]).run()
    assert not at.exception
    df = at.dataframe[0].value
    assert len(df) == 3 and int(df["read calls"][0]) == 8192 and bool(df["correct"].all())
