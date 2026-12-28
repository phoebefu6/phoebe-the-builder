"""Late-arriving facts: one fictional shop, every order stamped with the day it happened AND the day it reached the
warehouse. Each way of producing "the month's number" is run in DuckDB against the same rows; the truth is the sum
of every row once all of them have landed.

Feeds and lags are stated assumptions, not measurements of any real company:
  web 70% of orders, same day; store 20%, next-day file; marketplace 10%, three-day partner feed;
  1.5% of all orders are late corrections that land 4 to 60 days after the event.
"""

from __future__ import annotations

from datetime import timedelta
from typing import Dict, List, Optional, Sequence, Tuple

import duckdb
import numpy as np
import pandas as pd

START, DAYS = "2025-01-01", 730
FIRST, LAST = "2025-02-01", "2026-11-01"  # months analysed: Feb 2025 to Oct 2026, so every tail has landed
FEEDS: Dict[str, Tuple[float, int]] = {"web": (0.70, 0), "store": (0.20, 1), "marketplace": (0.10, 3)}
LATE_SHARE, MAX_LAG = 0.015, 60
WEEKDAY = [0.85, 0.85, 0.90, 0.95, 1.10, 1.30, 1.05]  # Monday to Sunday


def make_orders(seed: int = 7, start: str = START, days: int = DAYS, per_day: int = 400,
                feeds: Optional[Dict[str, Tuple[float, int]]] = None, late_share: float = LATE_SHARE,
                dec_peak: float = 1.6) -> pd.DataFrame:
    """Fictional orders with an event date and a loaded date."""
    feeds = feeds or FEEDS
    rng = np.random.default_rng(seed)
    dates = pd.date_range(start, periods=days, freq="D")
    factor = np.array(WEEKDAY)[dates.dayofweek] * np.where(dates.month == 12, dec_peak, 1.0)
    ev = np.repeat(np.arange(days), rng.poisson(per_day * factor))
    names = list(feeds)
    shares = np.array([feeds[k][0] for k in names], dtype=float)
    fi = rng.choice(len(names), size=len(ev), p=shares / shares.sum())
    lag = np.array([feeds[k][1] for k in names])[fi]
    late = rng.random(len(ev)) < late_share
    lag = np.where(late, np.maximum(lag + 1, np.minimum(3 + rng.geometric(0.1, len(ev)), MAX_LAG)), lag)
    amount = np.round(rng.lognormal(3.6, 0.6, len(ev)), 2)
    event_date = dates[ev]
    return pd.DataFrame({"order_id": np.arange(1, len(ev) + 1), "event_date": event_date,
                         "feed": np.array(names)[fi], "amount": amount, "lag_days": lag, "late": late,
                         "loaded_date": event_date + pd.to_timedelta(lag, unit="D")})


def outage_world(df: pd.DataFrame, feed: str = "store", first: str = "2026-06-26", last: str = "2026-06-30",
                 landed: str = "2026-07-06") -> pd.DataFrame:
    """The same orders, but one feed's files for the last days of a month all land together, late."""
    out = df.copy()
    hit = (out.feed == feed) & (out.event_date >= first) & (out.event_date <= last) & (out.loaded_date < landed)
    out.loc[hit, "loaded_date"] = pd.Timestamp(landed)
    out.loc[hit, "lag_days"] = (out.loc[hit, "loaded_date"] - out.loc[hit, "event_date"]).dt.days
    return out


def connect(df: pd.DataFrame, name: str = "orders",
            con: Optional[duckdb.DuckDBPyConnection] = None) -> duckdb.DuckDBPyConnection:
    con = con or duckdb.connect()
    con.register("_df", df)
    con.execute(f"create or replace table {name} as select order_id, event_date::DATE event_date, feed, amount, "
                "lag_days, late, loaded_date::DATE loaded_date from _df order by event_date, order_id")
    con.unregister("_df")
    return con


def close_table(con: duckdb.DuckDBPyConnection, ks: Sequence[int], first: str = FIRST, last: str = LAST,
                source: str = "orders") -> pd.DataFrame:
    """The month's number as a snapshot taken k days after month-end, next to the final number."""
    return con.execute(f"""
        with m as (select date_trunc('month', event_date)::DATE mth, last_day(event_date) eom, amount, loaded_date
                   from {source} where event_date >= ?::DATE and event_date < ?::DATE)
        select mth, k, sum(amount) filter (where loaded_date <= eom + k) seen, sum(amount) final
        from m cross join (select unnest(?)::INTEGER k) group by all order by all""",
                       [first, last, [int(k) for k in ks]]).df()


def gap_owner(con: duckdb.DuckDBPyConnection, k: int, first: str = FIRST, last: str = LAST) -> pd.DataFrame:
    """Who owns the revenue that is missing from a snapshot taken k days after month-end."""
    return con.execute("""
        select case when late then 'late corrections' else feed end as who, sum(amount) missing
        from orders where event_date >= ?::DATE and event_date < ?::DATE and loaded_date > last_day(event_date) + ?
        group by all order by missing desc""", [first, last, int(k)]).df()


def mtd_table(con: duckdb.DuckDBPyConnection, ds: Sequence[int], first: str = FIRST, last: str = LAST) -> pd.DataFrame:
    """Month-to-date on day d: what the warehouse holds that evening, the truth, and two versions of last month."""
    return con.execute("""
        with g as (select c, (c - interval 1 month)::DATE p, d
                   from (select distinct date_trunc('month', event_date)::DATE c from orders
                         where event_date >= ?::DATE and event_date < ?::DATE)
                   cross join (select unnest(?)::INTEGER d))
        select g.c mth, g.d,
          sum(o.amount) filter (where o.event_date >= g.c and o.loaded_date <= g.c + g.d - 1) seen,
          sum(o.amount) filter (where o.event_date >= g.c) true_cur,
          sum(o.amount) filter (where o.event_date < g.c and o.loaded_date <= g.c + g.d - 1) prev_now,
          sum(o.amount) filter (where o.event_date < g.c and o.loaded_date <= g.p + g.d - 1) prev_asof,
          sum(o.amount) filter (where o.event_date < g.c) true_prev
        from g join orders o on (o.event_date between g.c and g.c + g.d - 1)
                             or (o.event_date between g.p and g.p + g.d - 1)
        group by all order by all""", [first, last, [int(d) for d in ds]]).df()


def edge_table(con: duckdb.DuckDBPyConnection, first: str = FIRST, last: str = LAST) -> pd.DataFrame:
    """For every 'today': the latest 7 days against the 7 before, as held that evening and in truth, and the same
    comparison with the newest 3 days left out."""
    return con.execute("""
        with t as (select unnest(generate_series(?::DATE, ?::DATE - 1, interval 1 day))::DATE d)
        select t.d,
          sum(amount) filter (where event_date > t.d - 7 and loaded_date <= t.d) seen_a,
          sum(amount) filter (where event_date > t.d - 7) true_a,
          sum(amount) filter (where event_date <= t.d - 7 and event_date > t.d - 14 and loaded_date <= t.d) seen_b,
          sum(amount) filter (where event_date <= t.d - 7 and event_date > t.d - 14) true_b,
          sum(amount) filter (where event_date <= t.d - 3 and event_date > t.d - 10 and loaded_date <= t.d) seen3_a,
          sum(amount) filter (where event_date <= t.d - 3 and event_date > t.d - 10) true3_a,
          sum(amount) filter (where event_date <= t.d - 10 and event_date > t.d - 17 and loaded_date <= t.d) seen3_b,
          sum(amount) filter (where event_date <= t.d - 10 and event_date > t.d - 17) true3_b
        from t join orders o on o.event_date between t.d - 16 and t.d group by all order by all""",
                       [first, last]).df()


def completeness_by_age(con: duckdb.DuckDBPyConnection, ages: Sequence[int]) -> Dict[int, float]:
    """Share of a day's final revenue that the warehouse holds when the day is `age` days old."""
    lag = con.execute("select lag_days, sum(amount) a from orders group by all").df()
    return {int(a): float(lag.a[lag.lag_days <= a].sum() / lag.a.sum()) for a in ages}


def as_seen(con: duckdb.DuckDBPyConnection, today: str, back: int = 14) -> pd.DataFrame:
    """The daily chart as it looks on the evening of `today`, next to the final figures."""
    return con.execute("""
        select event_date, sum(amount) filter (where loaded_date <= ?::DATE) seen, sum(amount) final
        from orders where event_date between ?::DATE - ? and ?::DATE group by all order by all""",
                       [today, today, int(back) - 1, today]).df()


def load_month_table(con: duckdb.DuckDBPyConnection, first: str = FIRST, last: str = LAST) -> pd.DataFrame:
    """Revenue booked to the month it happened in, against revenue booked to the month it arrived in."""
    return con.execute("""
        select mth, sum(ev) by_event, sum(ld) by_load from (
          select date_trunc('month', event_date)::DATE mth, amount ev, 0 ld from orders
          union all select date_trunc('month', loaded_date)::DATE, 0, amount from orders)
        where mth >= ?::DATE and mth < ?::DATE group by all order by all""", [first, last]).df()


def hwm_loader(con: duckdb.DuckDBPyConnection, lookback: int, append_only: bool = False, source: str = "orders",
               first: str = FIRST, last: str = LAST) -> pd.DataFrame:
    """A daily incremental load run day by day: keep rows newer than the target's newest event date, minus a
    lookback window. Default is delete-then-insert of the window; append_only inserts without deleting."""
    con.execute(f"create or replace table wh as select order_id, event_date, feed, amount, late from {source} limit 0")
    day, end = con.execute(f"select min(event_date), max(loaded_date) from {source}").fetchone()
    while day <= end:
        hwm = con.execute("select coalesce(max(event_date), DATE '1900-01-01') from wh").fetchone()[0]
        cut = hwm - timedelta(days=int(lookback))
        if not append_only:
            con.execute("delete from wh where event_date > ?", [cut])
        con.execute(f"insert into wh select order_id, event_date, feed, amount, late from {source} "
                    "where loaded_date <= ? and event_date > ?", [day, cut])
        day += timedelta(days=1)
    return con.execute(f"""
        with s as (select case when late then 'late corrections' else feed end as who, sum(amount) final, count(*) n
                   from {source} where event_date >= ?::DATE and event_date < ?::DATE group by all),
             w as (select case when late then 'late corrections' else feed end as who, sum(amount) loaded,
                          count(*) n_rows, count(distinct order_id) n_orders
                   from wh where event_date >= ?::DATE and event_date < ?::DATE group by all)
        select s.who, s.final, s.n, coalesce(w.loaded, 0) loaded, coalesce(w.n_rows, 0) n_rows,
               coalesce(w.n_orders, 0) n_orders
        from s left join w using (who) order by s.final desc""", [first, last, first, last]).df()


def month_loaded(con: duckdb.DuckDBPyConnection, month: str, source: str = "orders") -> Tuple[float, float]:
    """(loaded, final) for one month after a hwm_loader run: wh against the source."""
    q = "select sum(amount) from {} where date_trunc('month', event_date)::DATE = ?::DATE"
    return (float(con.execute(q.format("wh"), [month]).fetchone()[0] or 0.0),
            float(con.execute(q.format(source), [month]).fetchone()[0]))


def days_to_complete(curve: pd.DataFrame, level: float) -> List[int]:
    """Per month, the first k where the snapshot reaches `level` of the final number."""
    ok = curve[curve.seen / curve.final >= level]
    return [int(v) for v in ok.groupby("mth").k.min()]
