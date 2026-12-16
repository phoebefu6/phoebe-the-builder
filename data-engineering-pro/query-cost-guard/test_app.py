"""Streamlit app renders, widgets addressed by key (no index-based set_value)."""

from __future__ import annotations

from streamlit.testing.v1 import AppTest


def test_app_runs_and_budget_moves_the_verdicts() -> None:
    at = AppTest.from_file("app.py", default_timeout=300).run()
    assert not at.exception
    assert len(at.dataframe[0].value) == 21
    assert (at.dataframe[0].value["truth"] == "over budget").sum() == 8
    assert at.metric[0].value == "$18.44"
    at.number_input(key="budget").set_value(10.0).run()
    assert not at.exception
    assert (at.dataframe[0].value["truth"] == "over budget").sum() == 5


def test_app_never_plans_anything_but_one_select() -> None:
    at = AppTest.from_file("app.py", default_timeout=300).run()
    for bad in ("DROP VIEW events", "SELECT 1; SELECT 2", "SELECT nope FROM events", "SELEC ("):
        at.text_area(key="sql").set_value(bad).run()
        assert not at.exception and at.error, bad
