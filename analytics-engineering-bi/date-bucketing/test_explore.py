"""Engine checks on dates where the right answer is known by hand."""

from __future__ import annotations

import datetime as dt

import explore as E
import pytest

MONDAY_WEEKS = ("duck_trunc", "duck_bucket", "duck_yearweek", "sqlite_GV", "sqlite_wd0", "pandas_resample",
                "pandas_period", "polars_truncate")
YEARS = E.date_range(dt.date(2024, 1, 1), dt.date(2027, 12, 31))
LABELS = E.week_labels(YEARS)


def at(key: str, d: dt.date) -> str:
    return LABELS[key][YEARS.index(d)]


def test_eight_readers_make_whole_monday_weeks() -> None:
    for k in MONDAY_WEEKS:
        assert E.audit(YEARS, LABELS[k])["matches"] == "Monday", k
    assert {k for k in E.READERS if E.audit(YEARS, LABELS[k])["matches"] == "Monday"} == set(MONDAY_WEEKS)
    assert not any(E.audit(YEARS, LABELS[k])["matches"] == "Sunday" for k in E.READERS)


def test_new_years_day_2027_belongs_to_iso_week_53_of_2026() -> None:
    d = dt.date(2027, 1, 1)
    assert d.isocalendar()[:2] == (2026, 53)
    assert at("duck_yearweek", d) == "2026-W53" and at("sqlite_GV", d) == "2026-W53"
    for k in ("duck_year_week", "pandas_year_week", "polars_year_week"):
        assert at(k, d) == "2027-W53", k
    assert at("python_U", d) == "2027-U00" and at("sqlite_W", d) == "2027-W00"


def test_calendar_year_with_iso_week_merges_two_ends_of_2024() -> None:
    g = E.groups(LABELS["duck_year_week"])["2024-W01"]
    days = [YEARS[i] for i in g]
    assert len(days) == 9 and days[0] == dt.date(2024, 1, 1) and days[-1] == dt.date(2024, 12, 31)
    a = E.audit(YEARS, LABELS["duck_year_week"])
    assert (a["long"], a["split"], a["days_off_monday"]) == (2, 2, 28)


def test_sqlite_weekday_1_idiom_puts_monday_in_the_week_before() -> None:
    assert dt.date(2026, 12, 28).weekday() == 0
    assert at("sqlite_wd1", dt.date(2026, 12, 28)) == "2026-12-21"
    assert at("sqlite_wd1", dt.date(2026, 12, 29)) == "2026-12-28"
    assert at("sqlite_wd0", dt.date(2026, 12, 28)) == "2026-12-28"


def test_resample_names_the_week_by_its_sunday() -> None:
    assert at("pandas_resample", dt.date(2026, 12, 28)) == "2027-01-03"
    assert at("pandas_period", dt.date(2026, 12, 28)) == "2026-12-28"


def test_sunday_has_three_day_numbers() -> None:
    n = E.weekday_numbers(dt.date(2026, 12, 27))
    assert sorted(set(n.values())) == [0, 6, 7]
    assert n["DuckDB  dayofweek(d)"] == 0 and n["pandas  dt.dayofweek"] == 6 and n["polars  dt.weekday()"] == 7


def test_flat_shop_weeks_and_months() -> None:
    s = E.shop(YEARS)
    assert set(E.weekly(s).round(6)) == {71500.0}
    assert E.weekly(s, 6).index[0].dayofweek == 6
    truth = E.monthly(s)
    for rule in ("start", "end", "middle"):
        for first in (0, 6):
            assert E.monthly(s, rule, first).sum() == pytest.approx(truth.sum())
    gap = E.monthly(s, "start", 0).reindex(truth.index) / truth - 1
    assert gap.max() == pytest.approx(0.1838, abs=1e-4) and gap.min() == pytest.approx(-0.1765, abs=1e-4)


def test_bad_ranges_are_refused() -> None:
    with pytest.raises(ValueError):
        E.date_range(dt.date(2026, 1, 2), dt.date(2026, 1, 1))
    with pytest.raises(ValueError):
        E.week_labels([dt.date(2026, 1, 2), dt.date(2026, 1, 1)])
    with pytest.raises(ValueError):
        E.week_labels([])
