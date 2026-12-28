"""Streamlit app renders; widgets addressed by key (no index-based set_value)."""

from __future__ import annotations

from streamlit.testing.v1 import AppTest


def app() -> AppTest:
    return AppTest.from_file("app.py", default_timeout=120).run()


def test_defaults_render_and_flag_the_month_end_close() -> None:
    at = app()
    assert not at.exception
    assert len(at.error) == 1 and "restated by up to" in at.error[0].value
    assert "month-end + " in at.error[0].value


def test_a_late_close_with_a_loose_limit_is_safe() -> None:
    at = app()
    at.number_input(key="close").set_value(7).run()
    at.number_input(key="limit").set_value(1.0).run()
    assert not at.exception and not at.error and len(at.success) == 1


def test_more_revenue_on_the_slow_feed_is_shorter() -> None:
    at = app()
    base = float(at.metric[0].value.rstrip("%"))
    at.number_input(key="share").set_value(100.0).run()
    assert not at.exception and float(at.metric[0].value.rstrip("%")) > 3 * base
