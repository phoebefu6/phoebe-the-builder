"""Streamlit app renders; widgets addressed by key (no index-based set_value)."""

from __future__ import annotations

from streamlit.testing.v1 import AppTest


def test_default_month_reads_high() -> None:
    at = AppTest.from_file("app.py", default_timeout=120).run()
    assert not at.exception
    assert len(at.error) == 1 and "reads high by 5.02 pp" in at.error[0].value


def test_other_worlds() -> None:
    at = AppTest.from_file("app.py", default_timeout=120).run()
    at.selectbox(key="world").set_value("big stores convert better").run()
    assert not at.exception and "reads low" in at.error[0].value
    at.selectbox(key="world").set_value("size unrelated to rate").run()
    assert not at.exception and len(at.success) == 1 and not at.error


def test_uploaded_csv_and_bad_csv() -> None:
    at = AppTest.from_file("app.py", default_timeout=120).run()
    at.file_uploader(key="csv").upload("t.csv", b"visits,orders\n900,90\n100,50\n0,0\n", "text/csv").run()
    assert not at.exception and at.metric[0].value == "14.00%" and at.metric[1].value == "30.00%"
    at.file_uploader(key="csv").upload("t.csv", b"a,b\n1,2\n", "text/csv").run()
    assert not at.exception and "needs numeric columns" in at.error[0].value
