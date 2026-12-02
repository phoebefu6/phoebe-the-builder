"""Streamlit app renders, widgets addressed by label (no index-based set_value)."""

from __future__ import annotations

from streamlit.testing.v1 import AppTest


def test_app_runs_and_reports_a_sibling_escape() -> None:
    at = AppTest.from_file("app.py", default_timeout=60).run()
    assert not at.exception
    name = [w for w in at.text_input if w.label == "Upload name"]
    assert len(name) == 1
    name[0].set_value("/etc/passwd").run()
    assert not at.exception
    joiners = at.dataframe[0].value
    lands = dict(zip(joiners["joiner"], joiners["lands"]))
    assert lands["os.path.join (posix)"] == "escapes"
    assert lands["werkzeug safe_join"] == "refused"
