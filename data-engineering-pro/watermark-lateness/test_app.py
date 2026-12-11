"""Streamlit app renders, widgets addressed by key (no index-based set_value)."""

from __future__ import annotations

from streamlit.testing.v1 import AppTest


def test_app_runs_and_clean_day_drops_little() -> None:
    at = AppTest.from_file("app.py", default_timeout=120).run()
    assert not at.exception
    df = at.dataframe[0].value
    d = dict(zip(df["strategy"], df["events dropped"]))
    assert d["global watermark, 2 min"] > 1000 and d["per-partition min + idle + 2 h updates"] == 0
    at.multiselect(key="hazards").set_value([]).run()
    assert not at.exception
    d = dict(zip(at.dataframe[0].value["strategy"], at.dataframe[0].value["events dropped"]))
    assert d["global watermark, 2 min"] == 0
