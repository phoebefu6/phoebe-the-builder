"""Streamlit app renders; widgets addressed by key (no index-based set_value)."""

from __future__ import annotations

from streamlit.testing.v1 import AppTest


def cheapest(at: AppTest) -> str:
    return str(at.metric[1].value)


def test_app_runs_and_dear_model_wins_by_default() -> None:
    at = AppTest.from_file("app.py", default_timeout=120).run()
    assert not at.exception
    assert str(at.metric[0].value) == "budget-nano" and cheapest(at) == "premium-large"


def test_free_escapes_flip_to_the_cascade() -> None:
    at = AppTest.from_file("app.py", default_timeout=120).run()
    at.number_input(key="escape").set_value(0.0).run()
    assert not at.exception and cheapest(at) == "cascade nano>mid>large"


def test_blind_validator_with_retries_shows_note() -> None:
    at = AppTest.from_file("app.py", default_timeout=120).run()
    at.slider(key="detect").set_value(0.0).run()
    assert not at.exception and len(at.info) == 1
