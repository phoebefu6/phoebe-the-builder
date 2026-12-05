"""Streamlit app renders, widgets addressed by label (no index-based set_value)."""

from __future__ import annotations

from streamlit.testing.v1 import AppTest


def test_app_runs_and_reports_case_insensitive_match() -> None:
    at = AppTest.from_file("app.py", default_timeout=60).run()
    assert not at.exception
    sel = [w for w in at.text_input if w.label == "SELECT"]
    assert len(sel) == 1
    sel[0].set_value('SELECT "ORDERID" FROM orders').run()
    assert not at.exception
    df = at.dataframe[0].value
    assert list(df["outcome"]) == ["ok", "ok"]
    assert list(df["result header"]) == ["OrderID", "OrderID"]
