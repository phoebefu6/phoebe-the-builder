"""Streamlit app renders, widgets addressed by label (no index-based set_value)."""

from __future__ import annotations

from streamlit.testing.v1 import AppTest


def test_app_runs_and_shows_bash_32_globstar_gap() -> None:
    at = AppTest.from_file("app.py", default_timeout=60).run()
    assert not at.exception
    pat = [w for w in at.text_input if w.label == "Pattern"]
    assert len(pat) == 1
    pat[0].set_value("**/app.log").run()
    assert not at.exception
    df = at.dataframe[0].value
    counts = dict(zip(df["matcher"], df["count"]))
    assert counts["bash 3.2"] == 1 and counts["glob recursive"] == 2
