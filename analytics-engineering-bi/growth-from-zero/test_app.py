"""Streamlit app renders; widgets addressed by key (no index-based set_value)."""

from __future__ import annotations

from streamlit.testing.v1 import AppTest


def app() -> AppTest:
    return AppTest.from_file("app.py", default_timeout=120).run()


def test_a_shrinking_loss_prints_a_fall() -> None:
    at = app()
    assert not at.exception
    assert at.metric[1].value == "rose" and at.metric[2].value == "-50.0%"
    assert len(at.error) == 1 and "wrong sign" in at.error[0].value


def test_a_zero_base_is_flagged_and_a_positive_base_is_calm() -> None:
    at = app()
    at.number_input(key="old").set_value(0.0).run()
    at.number_input(key="new").set_value(50.0).run()
    assert not at.exception and len(at.error) == 1 and "base is zero" in at.error[0].value
    assert at.metric[2].value == "+inf"
    at.number_input(key="old").set_value(40.0).run()
    assert not at.exception and not at.error and len(at.success) == 1 and at.metric[2].value == "+25.0%"


def test_portfolio_reacts_to_its_inputs() -> None:
    at = app()
    assert at.metric[3].value == "56"
    at.number_input(key="lines").set_value(600).run()
    assert not at.exception and at.metric[3].value != "56"
