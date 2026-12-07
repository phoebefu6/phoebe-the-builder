"""The findings the README states, asserted against the real readers (servers skipped when unavailable)."""

from __future__ import annotations

import datetime as dt

import explore as E
import numpy as np
import pytest


def out(eng: E.Engine, s: str) -> str:
    return E.probe(eng, s)["outcome"]


def test_classifier() -> None:
    assert E.classify(dt.date(2026, 3, 4), "03/04/2026") == "MDY"
    assert E.classify(dt.date(2026, 4, 3), "03/04/2026") == "DMY"
    assert E.classify(dt.date(2026, 3, 1), "March 2026") == "filled"
    assert E.classify(dt.date(2026, 3, 2), "2026-02-30") == "rolled"
    assert E.classify(dt.date(2004, 3, 26), "04/03/26") == "misread"
    assert E.classify(E.BEFORE_YEAR_1, "15") == "misread"
    assert E.classify(None, "15") == "null" and E.classify(ValueError(), "15") == "error"


def test_one_string_two_readings() -> None:
    assert out(E.Dateutil(), "03/04/2026") == "MDY"
    assert out(E.Polars(), "03/04/2026") == "DMY"
    assert out(E.IsoStrict(), "03/04/2026") == "error"


def test_dayfirst_flips_an_iso_date() -> None:
    assert out(E.Dateutil(dayfirst=True), "2026-03-04") == "misread"
    assert out(E.Pandas(dayfirst=True), "2026-03-04") == "misread"
    assert out(E.Dateutil(), "2026-03-04") == "as written"


def test_partial_dates_are_filled_from_today() -> None:
    today = dt.date.today()
    assert E.as_date(E.Dateutil().one("March 2026")) == dt.date(2026, 3, today.day if today.day <= 31 else 1)
    assert E.Pandas().one("March 2026") == dt.date(2026, 3, 1)


def test_two_digit_year_and_julian_day() -> None:
    assert E.as_date(E.DuckDB().one("04/03/26")) == dt.date(4, 3, 26)
    assert E.SQLite().one("2026") is E.BEFORE_YEAR_1
    assert out(E.SQLite(), "2026-02-30") == "rolled"


@pytest.mark.skipif(not E.NODE, reason="node not installed")
def test_node_iso_date_is_utc_midnight() -> None:
    assert E.Node("America/New_York").one("2026-03-04") == dt.date(2026, 3, 3)
    assert E.Node("Asia/Singapore").one("2026-03-04") == dt.date(2026, 3, 4)
    assert E.Node("Asia/Singapore").one("March 4") == dt.date(2001, 3, 4)


def test_uk_file_dateutil_silent_pandas_refuses_on_ambiguous_first_row() -> None:
    d, a = E.make_orders(np.random.default_rng(222))
    r = E.scenario(E.Dateutil(), d, a, "UK dd/mm/yyyy")
    assert not r["refused"] and r["wrong"] == 723 and r["empty"] == 0
    d2 = [dt.date(2026, 3, 4)] + d[1:]  # first row ambiguous
    assert E.scenario(E.Pandas(), d2, a, "UK dd/mm/yyyy")["refused"]
    assert E.scenario(E.Pandas(), d, a, "UK dd/mm/yyyy")["right"] == 2000


def test_polars_has_no_month_first_pattern() -> None:
    d, a = E.make_orders(np.random.default_rng(222))
    assert E.scenario(E.Polars(), d, a, "US mm/dd/yyyy")["refused"]
    assert E.scenario(E.Polars(), d, a, "UK dd/mm/yyyy")["right"] == 2000
