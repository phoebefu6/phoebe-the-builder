"""Streamlit app renders; widgets addressed by key (no index-based set_value)."""

from __future__ import annotations

from streamlit.testing.v1 import AppTest


def app() -> AppTest:
    return AppTest.from_file("app.py", default_timeout=120).run()


def test_defaults_render_and_flag_the_order() -> None:
    at = app()
    assert not at.exception
    assert len(at.error) == 1 and "depending on the order" in at.error[0].value
    assert at.metric[0].value == "+48,114" and at.metric[2].value == "visits or order value"


def test_one_driver_moving_is_safe() -> None:
    at = app()
    at.number_input(key="a_conversion").set_value(0.03).run()
    at.number_input(key="a_order value").set_value(60.0).run()
    assert not at.exception and not at.error and len(at.success) == 1
    assert at.metric[1].value == "0.00%"


def test_small_limit_flags_the_left_over() -> None:
    at = app()
    at.number_input(key="a_order value").set_value(62.0).run()
    at.number_input(key="limit").set_value(0.5).run()
    assert not at.exception and len(at.error) == 1 and "unassigned" in at.error[0].value


def test_zero_driver_reports_no_lmdi_answer() -> None:
    at = app()
    at.number_input(key="b_visits").set_value(0.0).run()
    assert not at.exception and len(at.info) == 1


def test_no_change_stops_cleanly() -> None:
    at = app()
    for k, v in (("a_visits", 100000.0), ("a_conversion", 0.03), ("a_order value", 60.0)):
        at.number_input(key=k).set_value(v).run()
    assert not at.exception and len(at.warning) == 1
