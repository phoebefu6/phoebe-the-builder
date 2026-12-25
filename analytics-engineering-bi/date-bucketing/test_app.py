"""Streamlit app renders; widgets addressed by key (no index-based set_value)."""

from __future__ import annotations

import datetime as dt

from streamlit.testing.v1 import AppTest


def app() -> AppTest:
    return AppTest.from_file("app.py", default_timeout=120).run()


def test_new_year_2027_is_named_six_ways_by_fifteen_readers_and_cut_short() -> None:
    at = app()
    assert not at.exception
    assert at.metric[0].value == "6" and at.metric[1].value == "6"
    assert len(at.error) == 1 and "6 of 15 readers" in at.error[0].value


def test_a_midyear_date_is_whole_everywhere() -> None:
    at = app()
    at.date_input(key="day").set_value(dt.date(2026, 6, 10)).run()
    assert not at.exception and at.metric[1].value == "0" and len(at.success) == 1 and not at.error


def test_month_rollup_reacts_to_the_week_start() -> None:
    at = app()
    assert at.metric[3].value == "18.4%"
    at.selectbox(key="first").set_value(6).run()
    assert not at.exception and at.metric[3].value == "16.4%"
    at.selectbox(key="rule").set_value("end").run()
    assert not at.exception and at.metric[3].value == "11.7%"
