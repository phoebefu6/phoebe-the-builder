"""Streamlit app renders, widgets addressed by key (no index-based set_value)."""

from __future__ import annotations

from streamlit.testing.v1 import AppTest


def test_app_runs_and_filters_changes() -> None:
    at = AppTest.from_file("app.py", default_timeout=120).run()
    assert not at.exception
    assert len(at.dataframe[0].value) == 24
    at.multiselect(key="changes").set_value(["reorder fields"]).run()
    assert not at.exception
    df = at.dataframe[0].value
    assert len(df) == 2 and set(df["parquet"]) == {"exact"}
