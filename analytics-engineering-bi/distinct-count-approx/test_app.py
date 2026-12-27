"""Streamlit app renders; widgets addressed by key (no index-based set_value)."""

from __future__ import annotations

from streamlit.testing.v1 import AppTest


def app() -> AppTest:
    return AppTest.from_file("app.py", default_timeout=120).run()


def test_defaults_render_and_exact_is_the_truth() -> None:
    at = app()
    assert not at.exception
    assert at.metric[0].value == "10,000"
    assert len(at.error) == 1 and "smaller than the error" in at.error[0].value


def test_a_large_change_is_safe_to_read() -> None:
    at = app()
    at.number_input(key="growth").set_value(50.0).run()
    at.number_input(key="retained").set_value(100.0).run()
    assert not at.exception and not at.error and len(at.success) == 1


def test_exact_follows_the_input() -> None:
    at = app()
    at.number_input(key="n").set_value(250).run()
    assert not at.exception and at.metric[0].value == "250"
