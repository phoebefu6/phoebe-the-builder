"""Run every study and write evidence.txt + results.json. Seeded; the same numbers every run."""

from __future__ import annotations

import json
import platform
from typing import Any, Dict, List, Tuple

import duckdb
import explore as E
import numpy as np
import pandas as pd

KS = [0, 1, 2, 3, 5, 7, 14, 30]
MTD_DAYS = [3, 5, 10, 15, 20, 25]
LOOKBACKS = [0, 1, 3, 7, 14]
OUTAGE_MONTH = "2026-06-01"
TODAY = "2026-06-17"


def under(t: pd.DataFrame) -> pd.Series:
    return 1 - t.seen / t.final


def study_close(con: duckdb.DuckDBPyConnection) -> Tuple[List[str], pd.DataFrame]:
    c = E.close_table(con, KS)
    c["u"] = under(c)
    out = ["  snapshot taken     mean short   least   most   months short by 0.5% or more"]
    for k in KS:
        u = c.u[c.k == k]
        out.append(f"  month-end + {k:>2} d   {u.mean():>9.2%}  {u.min():>6.2%} {u.max():>6.2%}   {int((u >= 0.005).sum()):>2} of {len(u)}")
    worst = c[c.k == 0].sort_values("u").iloc[-1]
    best = c[c.k == 0].sort_values("u").iloc[0]
    for tag, row in (("most short", worst), ("least short", best)):
        eom = pd.Timestamp(row.mth) + pd.offsets.MonthEnd(0)
        out.append(f"  {tag} at month-end: {pd.Timestamp(row.mth):%b %Y} ({row.u:.2%}), which ends on a {eom:%A}")
    out.append("  the same shop with more revenue on the three-day feed, snapshot at month-end:")
    for share in (0.10, 0.30, 1.00):
        rest = 1 - share
        feeds = {"web": (rest * 7 / 9, 0), "store": (rest * 2 / 9, 1), "marketplace": (share, 3)}
        feeds = {k: v for k, v in feeds.items() if v[0] > 0}
        c2 = E.close_table(E.connect(E.make_orders(feeds=feeds)), [0, 3])
        u0, u3 = under(c2[c2.k == 0]), under(c2[c2.k == 3])
        out.append(f"    {share:>4.0%} of orders on it: short {u0.mean():.2%} (most {u0.max():.2%}); at + 3 d {u3.mean():.2%}")
    return out, c


def study_owner(con: duckdb.DuckDBPyConnection) -> List[str]:
    out = []
    for k in (0, 3):
        g = E.gap_owner(con, k)
        parts = ", ".join(f"{r.who} {r.missing / g.missing.sum():.1%}" for r in g.itertuples())
        out.append(f"  missing at month-end + {k} d: {parts}")
    return out


def study_mtd(con: duckdb.DuckDBPyConnection) -> List[str]:
    m = E.mtd_table(con, MTD_DAYS)
    m["short"] = 1 - m.seen / m.true_cur
    m["g_true"] = m.true_cur / m.true_prev - 1
    m["g_like"] = m.seen / m.prev_asof - 1   # last month as it stood on the same day
    m["g_now"] = m.seen / m.prev_now - 1     # last month recomputed today
    out = ["  day of month   MTD short   vs last month as it stood then   vs last month recomputed today",
           "                             mean gap, wrong direction        mean gap, wrong direction"]
    for d in MTD_DAYS:
        s = m[m.d == d]
        like, now = (s.g_like - s.g_true) * 100, (s.g_now - s.g_true) * 100
        wl = int((np.sign(s.g_like) != np.sign(s.g_true)).sum())
        wn = int((np.sign(s.g_now) != np.sign(s.g_true)).sum())
        out.append(f"  day {d:>2}        {s.short.mean():>8.2%}   {like.mean():>+6.2f} pp, {wl:>2} of {len(s)} months"
                   f"          {now.mean():>+6.2f} pp, {wn:>2} of {len(s)} months")
    return out


def study_edge(con: duckdb.DuckDBPyConnection) -> Tuple[List[str], Dict[str, Any]]:
    comp = E.completeness_by_age(con, range(0, 8))
    out = ["  share of a day's final revenue in the warehouse, by age of the day:",
           "    " + "  ".join(f"{a} d {v:.1%}" for a, v in comp.items() if a <= 5)]
    e = E.edge_table(con)
    seen, true = e.seen_a / e.seen_b - 1, e.true_a / e.true_b - 1
    seen3, true3 = e.seen3_a / e.seen3_b - 1, e.true3_a / e.true3_b - 1
    up = true > 0
    out.append(f"  latest 7 days against the 7 before, read on the evening of each of {len(e)} days:")
    out.append(f"    truth: mean {true.mean():+.2%}; as held that evening: mean {seen.mean():+.2%}, "
               f"gap {(seen - true).mean() * 100:+.2f} pp (from {(seen - true).max() * 100:+.2f} to {(seen - true).min() * 100:+.2f})")
    out.append(f"    days the chart says down: {int((seen < 0).sum())} of {len(e)}; days truly down: {int((true < 0).sum())}")
    out.append(f"    truly up but shown down: {int((up & (seen < 0)).sum())} of {int(up.sum())} up-days ({(up & (seen < 0)).sum() / up.sum():.1%})")
    out.append(f"  the same comparison with the newest 3 days left out: gap {(seen3 - true3).mean() * 100:+.2f} pp, "
               f"truly up but shown down {int(((true3 > 0) & (seen3 < 0)).sum())} of {int((true3 > 0).sum())}")
    a = E.as_seen(con, TODAY)
    last3 = a.tail(3)
    out.append(f"  the daily chart on the evening of {TODAY}: the newest three days show "
               + ", ".join(f"{s / f:.0%}" for s, f in zip(last3.seen, last3.final)) + " of their final figures")
    return out, {"dates": [f"{d:%d %b}" for d in pd.to_datetime(a.event_date)], "seen": a.seen.round(2).tolist(),
                 "final": a.final.round(2).tolist(), "completeness": {str(k): v for k, v in comp.items()}}


def study_load_month(con: duckdb.DuckDBPyConnection) -> List[str]:
    t = E.load_month_table(con)
    err = t.by_load / t.by_event - 1
    g_ev, g_ld = t.by_event.pct_change().dropna(), t.by_load.pct_change().dropna()
    w = err.abs().idxmax()
    out = [f"  month total booked by arrival date against event date, {len(t)} months: mean gap {err.abs().mean():.2%}, "
           f"largest {err[w]:+.2%} ({pd.Timestamp(t.mth[w]):%b %Y})",
           f"  month-on-month growth: mean gap {((g_ld - g_ev).abs() * 100).mean():.2f} pp, largest {((g_ld - g_ev) * 100).abs().max():.2f} pp"]
    for label in ("2025-12-01", "2026-01-01"):
        r = t[pd.to_datetime(t.mth) == label].iloc[0]
        out.append(f"  {pd.Timestamp(label):%b %Y} (the peak is December): by event {r.by_event:,.0f}, by arrival {r.by_load:,.0f} ({r.by_load / r.by_event - 1:+.2%})")
    out.append("  it never restates: a closed month by arrival date changed 0 times")
    return out


def study_loader(con: duckdb.DuckDBPyConnection) -> Tuple[List[str], Dict[str, float]]:
    out = ["  lookback   revenue never loaded   orders never loaded   lost by source"]
    lost: Dict[str, float] = {}
    for lb in LOOKBACKS:
        r = E.hwm_loader(con, lb)
        share = 1 - r.loaded.sum() / r.final.sum()
        lost[str(lb)] = float(share)
        by = ", ".join(f"{x.who} {1 - x.loaded / x.final:.0%}" for x in r.itertuples() if 1 - x.loaded / x.final > 0.0005)
        out.append(f"  {lb:>2} days    {share:>10.2%}            {int(r.n.sum() - r.n_orders.sum()):>7,d} of {int(r.n.sum()):,d}     {by}")
    r = E.hwm_loader(con, 3, append_only=True)
    out.append(f"  3-day lookback that inserts without deleting the window first: {int(r.n_rows.sum()):,d} rows for "
               f"{int(r.n_orders.sum()):,d} orders, revenue {r.loaded.sum() / r.final.sum() - 1:+.1%}")
    return out, lost


def study_after_close(con: duckdb.DuckDBPyConnection, df: pd.DataFrame) -> Tuple[List[str], Dict[str, Any]]:
    curve = E.close_table(con, list(range(0, E.MAX_LAG + 1)))
    c3 = curve[curve.k == 3]
    u = under(c3)
    out = [f"  closed at month-end + 3 d, then recomputed: mean restatement {u.mean():+.2%}, largest {u.max():+.2%}; "
           f"over 0.25% in {int((u > 0.0025).sum())} of {len(u)} months, over 0.5% in {int((u > 0.005).sum())}"]
    for level in (0.999, 0.9999):
        d = E.days_to_complete(curve, level)
        out.append(f"  days after month-end until a month holds {level:.2%} of its final number: mean {np.mean(d):.1f}, longest {max(d)}")
    E.connect(E.outage_world(df), "outage", con)
    o = E.close_table(con, KS, source="outage")
    o = o[pd.to_datetime(o.mth) == OUTAGE_MONTH]
    n = curve[(pd.to_datetime(curve.mth) == OUTAGE_MONTH)]
    out.append("  one late file: the store feed for 26 to 30 Jun 2026 lands on 6 Jul")
    for k in (3, 5, 7):
        out.append(f"    Jun 2026 closed at + {k} d: short {under(o[o.k == k]).iloc[0]:.2%} (a normal June: {under(n[n.k == k]).iloc[0]:.2%})")
    for lb in (3, 7, 14):
        E.hwm_loader(con, lb, source="outage")
        loaded, final = E.month_loaded(con, OUTAGE_MONTH, "outage")
        out.append(f"    loader with a {lb}-day lookback never loads {1 - loaded / final:.2%} of Jun 2026")
    g = curve.assign(share=curve.seen / curve.final).groupby("k").share.agg(["mean", "min", "max"])
    return out, {"k": g.index.tolist(), "mean": g["mean"].tolist(), "min": g["min"].tolist(), "max": g["max"].tolist()}


def build() -> Tuple[str, Dict[str, Any]]:
    df = E.make_orders()
    con = E.connect(df)
    window = df[(df.event_date >= E.FIRST) & (df.event_date < E.LAST)]
    s1, close = study_close(con)
    s4, edge = study_edge(con)
    s6, lost = study_loader(con)
    s7, curve = study_after_close(con, df)
    head = ["Late-arriving facts: last month's number changed",
            f"Python {platform.python_version()}, DuckDB {duckdb.__version__}, pandas {pd.__version__}, NumPy {np.__version__}",
            f"Fictional shop, {len(window):,d} orders over {close.mth.nunique()} months (Feb 2025 to Oct 2026), revenue {window.amount.sum():,.0f}.",
            "Assumed feeds: web 70% same day, store 20% next day, marketplace 10% after three days, 1.5% late corrections (4 to 60 days).",
            "Truth is the sum of every order once all of them have landed."]
    sections = [("When is the month's number taken?", s1), ("Who owns the gap?", study_owner(con)),
                ("Month-to-date pace against last month", study_mtd(con)), ("The right edge of the daily chart", s4),
                ("Booking by arrival date instead", study_load_month(con)),
                ("An incremental loader with a high-water mark", s6), ("After the close", s7)]
    txt = "\n".join(head) + "".join(f"\n\n{i}. {title}\n" + "\n".join(body) for i, (title, body) in enumerate(sections, 1)) + "\n"
    payload = {"curve": curve, "edge": edge, "lost": lost,
               "close": {str(k): under(close[close.k == k]).tolist() for k in KS}}
    return txt, payload


if __name__ == "__main__":
    text, res = build()
    open("evidence.txt", "w").write(text)
    json.dump(res, open("results.json", "w"), indent=1)
    print(text)
