"""Streamlit app renders; widgets addressed by key (no index-based set_value)."""

from __future__ import annotations

from streamlit.testing.v1 import AppTest


def test_default_names_the_broken_segment() -> None:
    at = AppTest.from_file("app.py", default_timeout=120).run()
    assert not at.exception
    assert len(at.error) == 1 and "country=DE & device=android" in at.error[0].value


def test_pure_mix_shift_is_called_mix() -> None:
    at = AppTest.from_file("app.py", default_timeout=120).run()
    at.slider(key="drop").set_value(0.0).run()
    at.slider(key="paid").set_value(0.30).run()
    assert not at.exception and len(at.warning) == 1


def test_nothing_changed_says_nothing() -> None:
    at = AppTest.from_file("app.py", default_timeout=120).run()
    at.slider(key="drop").set_value(0.0).run()
    assert not at.exception and len(at.success) == 1
