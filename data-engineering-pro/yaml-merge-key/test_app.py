"""Headless Streamlit checks, widgets addressed BY KEY, every banner branch shown reachable."""

from __future__ import annotations

import pytest

pytest.importorskip("streamlit")
from streamlit.testing.v1 import AppTest  # noqa: E402


def _run(value: str = "__default__") -> AppTest:
    at = AppTest.from_file("app.py", default_timeout=120)
    at.run()
    if value != "__default__":
        at.text_area(key="doc").set_value(value).run()
    assert not at.exception
    return at


def test_default_merge_config_makes_readers_disagree() -> None:
    assert "readers disagree" in _run().error[0].value


def test_plain_config_reaches_success() -> None:
    at = _run("name: web\ntags: [blue, green]\n")  # strings only: BaseLoader and strictyaml type nothing
    assert not at.error and "same thing" in at.success[0].value


def test_empty_config_reaches_warning() -> None:
    assert "Empty document" in _run("   ").warning[0].value
