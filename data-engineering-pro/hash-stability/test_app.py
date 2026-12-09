"""Streamlit app renders, widgets addressed by label (no index-based set_value)."""

from __future__ import annotations

from streamlit.testing.v1 import AppTest


def by_label(widgets, label):
    found = [w for w in widgets if w.label == label]
    assert len(found) == 1, label
    return found[0]


def table(at):
    df = at.dataframe[0].value
    return {r["recipe"]: r for r in df.to_dict("records")}


def test_default_record_only_the_canonical_recipe_survives() -> None:
    at = AppTest.from_file("app.py", default_timeout=120).run()
    assert not at.exception
    got = table(at)
    assert got["hash(tuple(values))"]["three new processes"] == "KEY CHANGED"
    assert got["md5(json sort_keys)"]["three new processes"] == "same key"
    assert got["md5(json sort_keys)"]["qty arrives as 3.0, not 3"] == "KEY CHANGED"
    assert at.metric[0].value == "1 of 10"


def test_a_list_treated_as_a_set_breaks_the_printed_recipes() -> None:
    at = AppTest.from_file("app.py", default_timeout=120).run()
    by_label(at.text_area, "Record (JSON object)").set_value(
        '{"id": "A", "tags": ["gift", "priority", "fragile", "backorder", "wholesale", "sample"]}').run()
    assert not at.exception
    got = table(at)
    assert got["md5(str(row))"]["three new processes"] == "KEY CHANGED"
    assert got["typed canonical sha256"]["three new processes"] == "same key"


def test_not_json_shows_an_error_and_no_table() -> None:
    at = AppTest.from_file("app.py", default_timeout=120).run()
    by_label(at.text_area, "Record (JSON object)").set_value("order 1001").run()
    assert not at.exception and len(at.error) == 1 and len(at.dataframe) == 0
