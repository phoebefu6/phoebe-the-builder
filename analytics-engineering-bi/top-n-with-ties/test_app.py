"""Streamlit app renders; widgets addressed by key (no index-based set_value)."""

from __future__ import annotations

from streamlit.testing.v1 import AppTest


def test_default_month_shows_the_tie() -> None:
    at = AppTest.from_file("app.py", default_timeout=120).run()
    assert not at.exception
    assert len(at.error) == 1 and "7 reps share 10th place" in at.error[0].value


def test_revenue_to_the_cent_has_no_tie() -> None:
    at = AppTest.from_file("app.py", default_timeout=120).run()
    at.selectbox(key="grain").set_value("revenue to the cent").run()
    assert not at.exception and len(at.success) == 1 and not at.error
