"""Streamlit app renders, widgets addressed by key (no index-based set_value)."""

from __future__ import annotations

from streamlit.testing.v1 import AppTest


def roi(at: AppTest) -> float:
    return float(at.metric[1].value.rstrip("x"))


def test_app_runs_at_point() -> None:
    at = AppTest.from_file("app.py", default_timeout=120).run()
    assert not at.exception and roi(at) == 2.78


def test_floor_is_below_one() -> None:
    at = AppTest.from_file("app.py", default_timeout=120).run()
    at.selectbox(key="stance").set_value("floor").run()
    assert not at.exception and roi(at) == 0.54


def test_knocking_bi_opinions_drops_value() -> None:
    at = AppTest.from_file("app.py", default_timeout=120).run()
    at.selectbox(key="knock").set_value("self-serve BI").run()
    assert not at.exception and roi(at) < 2.0
