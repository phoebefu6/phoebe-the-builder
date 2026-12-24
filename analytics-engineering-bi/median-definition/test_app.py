"""Streamlit app renders; widgets addressed by key (no index-based set_value)."""

from __future__ import annotations

from streamlit.testing.v1 import AppTest


def app() -> AppTest:
    return AppTest.from_file("app.py", default_timeout=120).run()


def test_default_column_splits_the_verdict() -> None:
    at = app()
    assert not at.exception and len(at.error) == 1 and "of 10 readers" in at.error[0].value


def test_pasted_numbers_and_percentile() -> None:
    at = app()
    at.text_area(key="nums").set_value("12 14 15 18 21 24\n38, 41, 47, 52, 60, 95").run()
    assert not at.exception and at.metric[0].value == "24.00" and at.metric[1].value == "38.00"
    at.selectbox(key="pct").set_value(95).run()
    assert not at.exception and at.metric[0].value == "60.00" and at.metric[1].value == "107.25"
    at.number_input(key="limit").set_value(500.0).run()
    assert not at.exception and len(at.success) == 1 and not at.error


def test_bad_input_is_explained() -> None:
    at = app()
    for bad, msg in (("1, two, 3", "not a number"), ("5", "at least two"), ("1 2 nan", "at least two")):
        at.text_area(key="nums").set_value(bad).run()
        assert not at.exception and msg in at.error[0].value
