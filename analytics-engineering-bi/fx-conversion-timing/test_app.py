"""Streamlit app renders; widgets addressed by key (no index-based set_value)."""

from __future__ import annotations

from streamlit.testing.v1 import AppTest


def app() -> AppTest:
    return AppTest.from_file("app.py", default_timeout=120).run()


def test_defaults_render_and_flag_the_latest_rate_dashboard() -> None:
    at = app()
    assert not at.exception
    assert len(at.error) == 1 and "moves a closed month by up to" in at.error[0].value
    assert at.metric[0].value == "monthly average rate"


def test_a_loose_limit_is_safe() -> None:
    at = app()
    at.number_input(key="limit").set_value(10.0).run()
    assert not at.exception and not at.error and len(at.success) == 1


def test_month_end_billing_makes_month_end_rate_the_closest() -> None:
    at = app()
    at.number_input(key="late").set_value(90.0).run()
    assert not at.exception and at.metric[0].value == "month-end rate"


def test_more_volatility_moves_history_more() -> None:
    at = app()
    base = float(at.metric[1].value.rstrip("%"))
    at.number_input(key="vol").set_value(2.0).run()
    assert not at.exception and float(at.metric[1].value.rstrip("%")) > 1.5 * base
