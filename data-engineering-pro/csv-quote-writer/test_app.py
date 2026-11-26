"""Headless Streamlit checks, widgets addressed BY KEY, every banner branch shown reachable."""

from __future__ import annotations

import pytest

pytest.importorskip("streamlit")
from streamlit.testing.v1 import AppTest  # noqa: E402


def _run(value: str = "__default__") -> AppTest:
    at = AppTest.from_file("app.py", default_timeout=120)
    at.run()
    if value != "__default__":
        at.text_area(key="value").set_value(value).run()
    assert not at.exception
    return at


def test_default_quoted_comma_breaks_some_writers() -> None:
    at = _run()
    assert "csv backslash" in at.error[0].value and "naive join" in at.error[0].value


def test_plain_value_reaches_success() -> None:
    at = _run("plain words")
    assert not at.error and "reads back exactly" in at.success[0].value


def test_empty_value_reaches_warning() -> None:
    assert "Empty value" in _run("").warning[0].value
