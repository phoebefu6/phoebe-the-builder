"""Streamlit app renders, widgets addressed by key (no index-based set_value)."""

from __future__ import annotations

from streamlit.testing.v1 import AppTest


def test_app_runs_and_filters_queries() -> None:
    at = AppTest.from_file("app.py", default_timeout=180).run()
    assert not at.exception
    assert len(at.dataframe[0].value) == 17
    at.multiselect(key="queries").set_value(["dt >= '2026-3-1' (no zero pad)"]).run()
    assert not at.exception
    df = at.dataframe[0].value
    assert len(df) == 1 and df["pyarrow"][0].startswith("wrong") and df["duckdb"][0].startswith("pruned")
