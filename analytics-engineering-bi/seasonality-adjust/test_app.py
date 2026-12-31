"""Streamlit app renders; widgets addressed by key."""

from __future__ import annotations

from streamlit.testing.v1 import AppTest


def app() -> AppTest:
    return AppTest.from_file("app.py", default_timeout=120).run()


def test_default_december_matches_the_evidence() -> None:
    at = app()
    assert not at.exception and not at.error
    assert at.metric[0].value == "+7.17%" and at.metric[1].value == "+5.53%"
    assert len(at.warning) == 1 and "disagree" in at.warning[0].value


def test_short_history_is_flagged() -> None:
    at = app()
    at.slider(key="last").set_value(30).run()
    assert not at.exception and any("Under five years" in i.value for i in at.info)
