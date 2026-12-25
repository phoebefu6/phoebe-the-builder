"""One calendar, many weeks: what fifteen real readers call "the week" of a date, and what that does to a report.

The readers are DuckDB, SQLite, pandas, polars and the Python standard library, run, not modelled. Each one is asked
for the week of every date in a range; the answers are compared as groupings (which days end up together) and as
labels (what the group is called). The shop used for the money sections is fictional.
"""

from __future__ import annotations

import datetime as dt
import sqlite3
from typing import Dict, List

import duckdb
import numpy as np
import pandas as pd
import polars as pl

READERS: Dict[str, str] = {
    "duck_trunc": "DuckDB  date_trunc('week', d)",
    "duck_bucket": "DuckDB  time_bucket(INTERVAL 7 DAYS, d)",
    "duck_yearweek": "DuckDB  yearweek(d)",
    "duck_year_week": "DuckDB  year(d), week(d)",
    "duck_U": "DuckDB  strftime(d, '%Y-%U')",
    "sqlite_W": "SQLite  strftime('%Y-%W', d)",
    "sqlite_GV": "SQLite  strftime('%G-%V', d)",
    "sqlite_wd1": "SQLite  date(d, 'weekday 1', '-7 days')",
    "sqlite_wd0": "SQLite  date(d, 'weekday 0', '-6 days')",
    "pandas_resample": "pandas  resample('W')",
    "pandas_period": "pandas  dt.to_period('W')",
    "pandas_year_week": "pandas  dt.year, isocalendar().week",
    "polars_truncate": "polars  dt.truncate('1w')",
    "polars_year_week": "polars  dt.year(), dt.week()",
    "python_U": "Python  strftime('%Y-%U')",
}
WEEKDAY_READERS: Dict[str, str] = {
    "DuckDB  dayofweek(d)": "duck_dow", "DuckDB  isodow(d)": "duck_isodow", "SQLite  strftime('%w', d)": "sqlite_w",
    "SQLite  strftime('%u', d)": "sqlite_u", "pandas  dt.dayofweek": "pandas", "polars  dt.weekday()": "polars",
    "Python  date.weekday()": "py_weekday", "Python  date.isoweekday()": "py_iso",
}
DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
PROFILE = [0.80, 0.80, 0.85, 0.90, 1.10, 1.40, 1.30]  # fictional shop, Monday first: a weekend-heavy week
BASE = 10_000.0  # mean daily revenue of the fictional shop


def date_range(start: dt.date, end: dt.date) -> List[dt.date]:
    if end < start:
        raise ValueError("the end date is before the start date")
    return [start + dt.timedelta(days=i) for i in range((end - start).days + 1)]


def week_labels(dates: List[dt.date]) -> Dict[str, List[str]]:
    """Ask every reader which week each date belongs to. Dates must be sorted and unique."""
    if not dates or sorted(set(dates)) != list(dates):
        raise ValueError("need a sorted list of unique dates")
    frame = pd.DataFrame({"d": pd.to_datetime(dates)})
    con = duckdb.connect()
    con.register("frame", frame)
    rows = con.execute(
        "SELECT strftime(date_trunc('week', d::DATE), '%Y-%m-%d'), "
        "strftime(time_bucket(INTERVAL 7 DAYS, d::DATE), '%Y-%m-%d'), "
        "(yearweek(d::DATE) // 100)::VARCHAR || '-W' || lpad((yearweek(d::DATE) % 100)::VARCHAR, 2, '0'), "
        "year(d)::VARCHAR || '-W' || lpad(week(d)::VARCHAR, 2, '0'), strftime(d::DATE, '%Y-U%U') "
        "FROM frame ORDER BY d").fetchall()
    con.close()
    out: Dict[str, List[str]] = dict(zip(("duck_trunc", "duck_bucket", "duck_yearweek", "duck_year_week", "duck_U"),
                                         map(list, zip(*rows))))
    lite = sqlite3.connect(":memory:")
    lite.execute("CREATE TABLE t (d TEXT)")
    lite.executemany("INSERT INTO t VALUES (?)", [(d.isoformat(),) for d in dates])
    rows = lite.execute("SELECT strftime('%Y-W%W', d), strftime('%G-W%V', d), date(d, 'weekday 1', '-7 days'), "
                        "date(d, 'weekday 0', '-6 days') FROM t ORDER BY d").fetchall()
    lite.close()
    out.update(zip(("sqlite_W", "sqlite_GV", "sqlite_wd1", "sqlite_wd0"), map(list, zip(*rows))))
    s = frame["d"]
    marker = pd.Series(np.arange(len(s)), index=pd.DatetimeIndex(s))
    res = [""] * len(s)
    for label, grp in marker.resample("W"):
        for i in grp.to_numpy():
            res[i] = label.strftime("%Y-%m-%d")
    out["pandas_resample"] = res
    out["pandas_period"] = s.dt.to_period("W").dt.start_time.dt.strftime("%Y-%m-%d").tolist()
    iso = s.dt.isocalendar()
    out["pandas_year_week"] = [f"{y}-W{w:02d}" for y, w in zip(s.dt.year, iso["week"])]
    p = pl.Series("d", dates)
    out["polars_truncate"] = p.dt.truncate("1w").dt.strftime("%Y-%m-%d").to_list()
    out["polars_year_week"] = [f"{y}-W{w:02d}" for y, w in zip(p.dt.year().to_list(), p.dt.week().to_list())]
    out["python_U"] = [d.strftime("%Y-U%U") for d in dates]
    return {k: out[k] for k in READERS}


def reference(dates: List[dt.date], first_day: int = 0) -> List[str]:
    """The plain rule: the week starts on `first_day` (0 = Monday, 6 = Sunday) and is labelled by its start date."""
    return [(d - dt.timedelta(days=(d.weekday() - first_day) % 7)).isoformat() for d in dates]


def groups(labels: List[str]) -> Dict[str, List[int]]:
    out: Dict[str, List[int]] = {}
    for i, lab in enumerate(labels):
        out.setdefault(lab, []).append(i)
    return out


def audit(dates: List[dt.date], labels: List[str]) -> Dict[str, object]:
    """Compare one reader's weeks with whole Monday and Sunday weeks, as groupings (the label itself is ignored)."""
    g = groups(labels)
    sizes = [len(v) for v in g.values()]
    split = sum(1 for v in g.values() if v[-1] - v[0] + 1 > len(v))
    res: Dict[str, object] = {"buckets": len(g), "short": sum(1 for n in sizes if n < 7),
                              "long": sum(1 for n in sizes if n > 7), "split": split}
    mine = {i: tuple(v) for v in g.values() for i in v}
    for name, first in (("monday", 0), ("sunday", 6)):
        ref = {i: tuple(v) for v in groups(reference(dates, first)).values() for i in v}
        res[f"days_off_{name}"] = sum(1 for i in mine if mine[i] != ref[i])
    res["matches"] = "Monday" if res["days_off_monday"] == 0 else "Sunday" if res["days_off_sunday"] == 0 else "neither"
    return res


def weekday_numbers(d: dt.date) -> Dict[str, int]:
    """The number each reader gives to the day of the week."""
    duck = duckdb.sql(f"SELECT dayofweek(DATE '{d}'), isodow(DATE '{d}')").fetchone()
    lite = sqlite3.connect(":memory:").execute("SELECT strftime('%w', ?), strftime('%u', ?)", (str(d), str(d))).fetchone()
    vals = [duck[0], duck[1], int(lite[0]), int(lite[1]), int(pd.Timestamp(d).dayofweek),
            int(pl.Series([d]).dt.weekday()[0]), d.weekday(), d.isoweekday()]
    return dict(zip(WEEKDAY_READERS, vals))


def shop(dates: List[dt.date], rng: np.random.Generator = None, noise: float = 0.0) -> pd.Series:
    """Daily revenue of the fictional shop: a fixed weekday profile, no trend, optional lognormal noise."""
    x = np.array([BASE * PROFILE[d.weekday()] for d in dates])
    if rng is not None and noise > 0:
        x = x * np.exp(noise * rng.standard_normal(len(x)))
    return pd.Series(x, index=pd.DatetimeIndex(pd.to_datetime(dates)))


def weekly(s: pd.Series, first_day: int = 0, whole_only: bool = True) -> pd.Series:
    """Weekly totals keyed by the week's start date."""
    start = s.index - pd.to_timedelta((s.index.dayofweek - first_day) % 7, unit="D")
    g = s.groupby(start)
    w = g.sum()
    return w[g.count() == 7] if whole_only else w


def monthly(s: pd.Series, rule: str = "by_day", first_day: int = 0) -> pd.Series:
    """Month totals. `by_day` is the truth; the others roll WEEKLY totals up, filing each week under one month:
    the month of its first day (`start`), its last day (`end`) or its fourth day (`middle`, the ISO idea)."""
    if rule == "by_day":
        return s.groupby(s.index.to_period("M")).sum()
    offset = {"start": 0, "end": 6, "middle": 3}[rule]
    w = weekly(s, first_day, whole_only=False)
    return w.groupby((w.index + pd.Timedelta(days=offset)).to_period("M")).sum()
