"""Streamlit app renders; widgets addressed by key (no index-based set_value)."""

from __future__ import annotations

import explore as E
from streamlit.testing.v1 import AppTest


def table(at):
    return {r["builder"]: r for r in at.dataframe[0].value.to_dict("records")}


def test_default_only_the_rebuild_matches() -> None:
    at = AppTest.from_file("app.py", default_timeout=120).run()
    assert not at.exception
    assert at.metric[0].value == "1 of 7"
    got = table(at)
    assert got["events, rebuild by event time"]["wrong as-of answers"] == 0
    assert got["snapshot diff, SQL <>"]["wrong as-of answers"] > 0


def test_every_hazard_off_all_seven_match() -> None:
    at = AppTest.from_file("app.py", default_timeout=120).run()
    for h in E.HAZARDS:
        at.checkbox(key=h).uncheck()
    at.run()
    assert not at.exception
    assert at.metric[0].value == "7 of 7"


def test_nulls_only_breaks_the_two_naive_comparisons() -> None:
    at = AppTest.from_file("app.py", default_timeout=120).run()
    for h in E.HAZARDS:
        if h != "nulls":
            at.checkbox(key=h).uncheck()
    at.run()
    assert not at.exception
    assert at.metric[0].value == "5 of 7"
