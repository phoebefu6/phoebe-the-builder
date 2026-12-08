"""The findings the README states, asserted against the real readers and rules."""

from __future__ import annotations

import datetime as dt

import explore as E
import numpy as np
import pytest

T = 1796688000 * 10**9  # 2026-12-08 00:00:00 UTC in ns


def out(r: E.Reader, unit: str, t: int = T) -> str:
    return E.probe(r, t, unit)["outcome"]


def test_classifier() -> None:
    assert E.classify(T, T) == "right" and E.classify(T - 1, T) == "too early" and E.classify(T + 1, T) == "too late"
    assert E.classify(None, T) == "null" and E.classify(ValueError(), T) == "error"
    assert E.classify(E.NOT_CONVERTED, T) == "not converted" and E.classify(E.FAR, T) == "too late"


def test_value_and_to_ns_round_trip() -> None:
    assert E.value(T, "ms") == 1796688000000
    assert E.to_ns(dt.datetime(2026, 12, 8, 8, tzinfo=dt.timezone(dt.timedelta(hours=8)))) == T
    assert E.to_ns("2026-12-08 00:00:00") == T and E.to_ns("58904-10-11 00:00:00") is E.FAR


def test_pandas_default_is_ns_so_seconds_say_1970() -> None:
    p = E.probe(E.PandasToDatetime(), T, "s")
    assert p["outcome"] == "too early" and p["raw"].startswith("1970-01-01")
    assert out(E.PandasToDatetime(), "ns") == "right"


def test_polars_two_defaults_disagree() -> None:
    assert out(E.PolarsFromEpoch(), "s") == "right" and out(E.PolarsCast(), "s") == "too early"
    assert out(E.PolarsCast(), "us") == "right" and out(E.PolarsFromEpoch(), "us") == "error"


def test_duckdb_seconds_reader_returns_year_58904_for_ms() -> None:
    p = E.probe(E.DuckDB("to_timestamp", "seconds"), T, "ms")
    assert p["outcome"] == "too late" and p["raw"].startswith("58904")


def test_arrow_guesses_right_today_and_wrong_for_1970() -> None:
    a = E.ArrowGet()
    assert [out(a, u) for u in E.UNITS] == ["right", "right", "right", "error"]
    assert out(a, "ms", 14256000 * 10**9) == "too late"


def test_read_json_leaves_early_seconds_as_integers_and_one_zero_blocks_a_column() -> None:
    r = E.PandasReadJson()
    assert out(r, "s", 14256000 * 10**9) == "not converted"
    good = [E.value(d * E.DAY_NS, "ms") for d in (200, 400, 900)]
    assert all(x is not E.NOT_CONVERTED for x in r.column(good))
    assert all(x is E.NOT_CONVERTED for x in r.column(good + [0]))


@pytest.mark.parametrize("pick", [E.pick_digits, E.pick_magnitude, E.pick_window_2000])
def test_bisected_sweep_equals_the_daily_sweep(pick) -> None:
    rule = E.Rule("x", "", pick)
    for u in ("s", "ms"):
        assert [tuple(s) for s in E.sweep(rule, u)] == E.sweep_daily(rule, u)


def test_wrong_ranges_of_the_pasted_rules() -> None:
    bad = lambda pick, u: [s for s in E.sweep(E.Rule("x", "", pick), u) if s[2] == "wrong"]  # noqa: E731
    assert bad(E.pick_magnitude, "s") == [] and bad(E.pick_digits, "s") == []
    assert bad(E.pick_magnitude, "ms") == [("1966-11-01", "1969-12-31", "wrong"), ("1970-01-02", "1973-03-03", "wrong")]
    assert bad(E.pick_digits, "ms") == [("1969-09-08", "1969-12-31", "wrong"), ("1970-01-02", "1970-04-26", "wrong")]


def test_customer_table_main_seed() -> None:
    c = E.make_customers(np.random.default_rng(223))
    rs = {r.name: r for r in E.rules()}
    assert E.scenario(rs["magnitude"], c["signup"], "ms") == {"right": 3000, "wrong": 0, "refused": 0}
    assert E.scenario(rs["magnitude"], c["dob"], "ms")["wrong"] == 253
    assert E.scenario(rs["digit count"], c["dob"], "ms")["wrong"] == 28
    assert E.scenario(rs["pandas read_json"], c["dob"], "ms")["refused"] == 3000
    assert E.scenario(E.column_median_rule(), c["dob"], "ms")["right"] == 3000
    assert E.scenario(E.column_median_rule(), c["cohort"], "ms")["wrong"] == 2999
