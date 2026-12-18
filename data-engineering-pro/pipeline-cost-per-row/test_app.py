"""Streamlit app renders, widgets addressed by key (no index-based set_value)."""

from __future__ import annotations

from streamlit.testing.v1 import AppTest


def test_app_runs_and_full_rebuild_is_fixed() -> None:
    at = AppTest.from_file("app.py", default_timeout=120).run()
    assert not at.exception
    assert len(at.dataframe[0].value) == 6 and at.metric[2].value == "go incremental"


def test_nobody_reads_it() -> None:
    at = AppTest.from_file("app.py", default_timeout=120).run()
    at.number_input(key="need").set_value(0).run()
    assert not at.exception and at.metric[2].value == "switch it off"


def test_shared_warehouse_is_cheaper() -> None:
    at = AppTest.from_file("app.py", default_timeout=120).run()
    own = float(at.metric[0].value.strip("$").replace(",", ""))
    at.checkbox(key="shared").set_value(True).run()
    shared = float(at.metric[0].value.strip("$").replace(",", ""))
    assert not at.exception and shared < own
