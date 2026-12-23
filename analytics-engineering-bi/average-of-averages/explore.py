"""The total row of a rate column: eleven real readers of "overall conversion" on one table, and what each returns.

A fictional chain: 40 stores in 4 formats, 30 days, visits ~ Poisson, orders ~ Binomial, and some store-days closed
(0 visits). The table carries visits, orders and the ready-made rate = orders / visits, as a dashboard extract does.
DuckDB, SQLite, pandas and NumPy are run, not modelled. BERKELEY is a real public table (1973 graduate admissions).
"""

from __future__ import annotations

import sqlite3
from typing import Dict, List, Tuple

import duckdb
import numpy as np
import pandas as pd

DAYS = 30
FORMATS: List[Tuple[str, int, float]] = [("flagship", 4, 1200.0), ("mall", 10, 400.0), ("street", 16, 150.0),
                                         ("kiosk", 10, 40.0)]
# conversion by format in each world; the store sizes are the same in all three
WORLDS: Dict[str, List[float]] = {
    "big stores convert worse": [0.08, 0.12, 0.18, 0.26],
    "size unrelated to rate": [0.15, 0.15, 0.15, 0.15],
    "big stores convert better": [0.26, 0.18, 0.12, 0.08],
}
WORSE = "big stores convert worse"

READERS: Dict[str, str] = {
    "duck_ratio": "DuckDB  SUM(orders) / SUM(visits)",
    "duck_weighted": "DuckDB  SUM(rate*visits) / SUM(visits)",
    "duck_avg": "DuckDB  AVG(rate)",
    "duck_avg_zero": "DuckDB  AVG(COALESCE(rate, 0))",
    "duck_avg_store": "DuckDB  AVG of each store's AVG(rate)",
    "duck_avg_format": "DuckDB  AVG of 4 correct format rates",
    "sqlite_avg": "SQLite  AVG(rate)",
    "sqlite_ratio": "SQLite  SUM(orders) / SUM(visits)",
    "pandas_margin": "pandas  pivot_table(margins=True) 'All'",
    "np_visits": "NumPy   average(rate, weights=visits)",
    "np_orders": "NumPy   average(rate, weights=orders)",
}

# UC Berkeley, fall 1973, six largest departments: (dept, men admitted, men rejected, women admitted, women rejected)
# Bickel, Hammel and O'Connell (1975), Science 187; the same counts ship with R as datasets::UCBAdmissions.
BERKELEY = [("A", 512, 313, 89, 19), ("B", 353, 207, 17, 8), ("C", 120, 205, 202, 391), ("D", 138, 279, 131, 244),
            ("E", 53, 138, 94, 299), ("F", 22, 351, 24, 317)]


def make_month(seed: int, world: str = WORSE, closed: float = 0.05, lift: float = 1.0,
               kiosk_traffic: float = 1.0, days_seed: int = 0) -> pd.DataFrame:
    """One row per store and day. `closed` is the chance of a 0-visit day; `lift` scales every store's true rate.

    Store traits (size, true rate) come from their own generator, so two months with one `seed` and different
    `days_seed` are the SAME stores on different days."""
    traits = np.random.default_rng([seed, 1])
    rng = np.random.default_rng([seed, 2, days_seed])
    parts, sid = [], 0
    for (fmt, n, size), rate in zip(FORMATS, WORLDS[world]):
        for _ in range(n):
            mean = size * traits.lognormal(0, 0.25) * (kiosk_traffic if fmt == "kiosk" else 1.0)
            p = float(np.clip(rate * traits.lognormal(0, 0.10) * lift, 0, 1))
            visits = rng.poisson(mean, DAYS) * (rng.random(DAYS) >= closed)
            parts.append(pd.DataFrame({"store": sid, "format": fmt, "day": range(1, DAYS + 1), "visits": visits,
                                       "orders": rng.binomial(visits, p)}))
            sid += 1
    df = pd.concat(parts, ignore_index=True).astype({"visits": "int64", "orders": "int64"})
    df["rate"] = df.orders / df.visits.where(df.visits > 0)  # a closed day has no rate, not a rate of 0
    return df


def true_rate(df: pd.DataFrame) -> float:
    return float(df.orders.sum() / df.visits.sum())


def read_all(df: pd.DataFrame) -> Dict[str, float]:
    """Ask every reader for the overall conversion of the same table."""
    con = duckdb.connect()
    con.register("frame", df)
    con.execute("CREATE TABLE t AS SELECT * REPLACE (CASE WHEN visits > 0 THEN rate END AS rate) FROM frame")
    lite = sqlite3.connect(":memory:")
    df.to_sql("t", lite, index=False)
    duck = {
        "duck_ratio": "SELECT SUM(orders) / SUM(visits) FROM t",
        "duck_weighted": "SELECT SUM(rate * visits) / SUM(visits) FROM t",
        "duck_avg": "SELECT AVG(rate) FROM t",
        "duck_avg_zero": "SELECT AVG(COALESCE(rate, 0)) FROM t",
        "duck_avg_store": "SELECT AVG(r) FROM (SELECT AVG(rate) r FROM t GROUP BY store)",
        "duck_avg_format": "SELECT AVG(r) FROM (SELECT SUM(orders) / SUM(visits) r FROM t GROUP BY format)",
    }
    out = {k: con.execute(q).fetchone()[0] for k, q in duck.items()}
    out["sqlite_avg"] = lite.execute("SELECT AVG(rate) FROM t").fetchone()[0]
    out["sqlite_ratio"] = lite.execute("SELECT SUM(orders) / SUM(visits) FROM t").fetchone()[0]
    piv = df.pivot_table(index="format", values="rate", aggfunc="mean", margins=True)
    out["pandas_margin"] = piv.loc["All", "rate"]
    out["np_visits"] = np.average(df.rate, weights=df.visits)
    out["np_orders"] = np.average(df.rate.fillna(0), weights=df.orders)
    con.close()
    lite.close()
    return {k: float(out[k]) for k in READERS}


def gap_identity(df: pd.DataFrame) -> Tuple[float, float]:
    """(AVG(rate) - true rate, -cov(visits, rate) / mean(visits)) over open rows: the same number, by algebra."""
    d = df[df.visits > 0]
    cov = float(((d.visits - d.visits.mean()) * (d.rate - d.rate.mean())).mean())
    return float(d.rate.mean()) - true_rate(d), -cov / float(d.visits.mean())


def average_by_grain(df: pd.DataFrame) -> Dict[str, Tuple[int, float]]:
    """Correct rates at each grain, then a plain average of them: (rows averaged, answer)."""
    out = {}
    for name, keys in [("store x day", ["store", "day"]), ("store", ["store"]), ("format x day", ["format", "day"]),
                       ("day", ["day"]), ("format", ["format"])]:
        g = df.groupby(keys)[["orders", "visits"]].sum()
        g = g[g.visits > 0]
        out[name] = (len(g), float((g.orders / g.visits).mean()))
    return out


def berkeley() -> pd.DataFrame:
    d = pd.DataFrame(BERKELEY, columns=["dept", "ma", "mr", "wa", "wr"])
    d["men_n"], d["women_n"] = d.ma + d.mr, d.wa + d.wr
    d["men"], d["women"] = d.ma / d.men_n, d.wa / d.women_n
    return d


def berkeley_totals() -> Dict[str, Tuple[float, float]]:
    """(men, women) admission rate under three total rows."""
    d = berkeley()
    w = d.men_n + d.women_n
    return {
        "pooled: SUM / SUM": (d.ma.sum() / d.men_n.sum(), d.wa.sum() / d.women_n.sum()),
        "plain average of 6 departments": (d.men.mean(), d.women.mean()),
        "both weighted by all applicants": (float((d.men * w).sum() / w.sum()), float((d.women * w).sum() / w.sum())),
    }
