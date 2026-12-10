"""Streamlit app renders, widgets addressed by key (no index-based set_value)."""

from __future__ import annotations

from streamlit.testing.v1 import AppTest


def test_app_runs_and_clean_log_is_exact() -> None:
    at = AppTest.from_file("app.py", default_timeout=120).run()
    assert not at.exception
    df = at.dataframe[0].value
    w = dict(zip(df["applier"], df["wrong"]))
    assert w["mirror: guarded + tombstones"] == 0 and w["ledger: add every message"] > 0
    at.multiselect(key="hazards").set_value([]).run()
    assert not at.exception
    assert int(at.dataframe[0].value["wrong"].sum()) == 0
