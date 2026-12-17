"""Streamlit app renders, widgets addressed by key (no index-based set_value)."""

from __future__ import annotations

from streamlit.testing.v1 import AppTest


def test_app_runs_and_inputs_move_the_winner() -> None:
    at = AppTest.from_file("app.py", default_timeout=120).run()
    assert not at.exception
    assert len(at.dataframe[0].value) == 6 and at.metric[0].value != "leave in Standard"
    at.number_input(key="size_kb").set_value(20.0).run()
    assert not at.exception and at.dataframe[0].value["billed"].nunique() == 1, "small objects must be skipped"
    at.checkbox(key="skip").set_value(False).run()
    assert not at.exception and at.metric[0].value == "leave in Standard"
    assert at.dataframe[0].value["billed"].nunique() > 1


def test_short_lived_data_stays_put() -> None:
    at = AppTest.from_file("app.py", default_timeout=120).run()
    at.number_input(key="keep").set_value(35).run()
    b = at.dataframe[0].value.set_index("policy")["billed"]
    assert not at.exception and b["IA at 30 days"] > b["leave in Standard"]
