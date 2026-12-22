"""Top-N with ties: which rows does "the top 10" return, and does it return the same ones twice?

A fictional sales team: 200 reps, monthly deals ~ Poisson(12), revenue per deal ~ lognormal. A bonus goes to "the top
10 by deals". Eight real readers answer that question on the same table: DuckDB and SQLite through SQL, pandas through
its own methods. Nothing here is a model of an engine: every answer is what the engine returned.
"""

from __future__ import annotations

import sqlite3
from typing import Dict, List, Tuple

import duckdb
import numpy as np
import pandas as pd

N_REPS = 200
TOP = 10
LAM = 12.0

METHODS: Dict[str, str] = {
    "duck_limit": "DuckDB  ORDER BY deals DESC LIMIT 10",
    "duck_row_number": "DuckDB  ROW_NUMBER() <= 10",
    "duck_rank": "DuckDB  RANK() <= 10",
    "duck_dense_rank": "DuckDB  DENSE_RANK() <= 10",
    "sqlite_limit": "SQLite  ORDER BY deals DESC LIMIT 10",
    "pandas_nlargest": "pandas  nlargest(10)",
    "pandas_head": "pandas  sort_values().head(10)",
    "duck_tiebreak": "DuckDB  ORDER BY deals DESC, rep_id LIMIT 10",
}

SQL: Dict[str, str] = {
    "duck_limit": "SELECT rep_id FROM t ORDER BY deals DESC LIMIT {n}",
    "duck_row_number": "SELECT rep_id FROM (SELECT rep_id, ROW_NUMBER() OVER (ORDER BY deals DESC) AS r FROM t) WHERE r <= {n}",
    "duck_rank": "SELECT rep_id FROM (SELECT rep_id, RANK() OVER (ORDER BY deals DESC) AS r FROM t) WHERE r <= {n}",
    "duck_dense_rank": "SELECT rep_id FROM (SELECT rep_id, DENSE_RANK() OVER (ORDER BY deals DESC) AS r FROM t) "
    "WHERE r <= {n}",
    "duck_tiebreak": "SELECT rep_id FROM t ORDER BY deals DESC, rep_id LIMIT {n}",
}


def make_month(seed: int, n: int = N_REPS, lam: float = LAM) -> pd.DataFrame:
    """One fictional month. Deals are counts, so ties are normal; revenue is continuous, rounded the way reports round it."""
    rng = np.random.default_rng(seed)
    deals = rng.poisson(lam, n)
    revenue = np.array([rng.lognormal(8.5, 0.6, d).sum() for d in deals])
    return pd.DataFrame({"rep_id": np.arange(n), "deals": deals, "revenue": revenue.round(2)})


def top_n(df: pd.DataFrame, method: str, n: int = TOP, col: str = "deals") -> List[int]:
    """The rep_ids the method returns, in the order the method returns them. df row order is the load order."""
    if method.startswith("duck_"):
        con = duckdb.connect()
        # a copy: DuckDB refuses a reversed (negative-stride) pandas view, which df.iloc[::-1] produces
        con.register("t", df.rename(columns={col: "deals"}).reset_index(drop=True).copy())
        out = [r[0] for r in con.execute(SQL[method].format(n=n)).fetchall()]
        con.close()
        return out
    if method == "sqlite_limit":
        con = sqlite3.connect(":memory:")
        con.execute("CREATE TABLE t (rep_id INTEGER, deals REAL)")
        con.executemany("INSERT INTO t VALUES (?, ?)", [(int(a), float(b)) for a, b in zip(df.rep_id, df[col])])
        out = [r[0] for r in con.execute(f"SELECT rep_id FROM t ORDER BY deals DESC LIMIT {n}").fetchall()]
        con.close()
        return out
    if method == "pandas_nlargest":
        return df.nlargest(n, col)["rep_id"].tolist()
    if method == "pandas_head":
        return df.sort_values(col, ascending=False).head(n)["rep_id"].tolist()
    raise ValueError(method)


def boundary(df: pd.DataFrame, n: int = TOP, col: str = "deals") -> Dict[str, float]:
    """The value in n-th place, how many reps beat it, and how many share it. Edge case: fewer rows than n."""
    if len(df) <= n:
        return {"value": float(df[col].min()) if len(df) else float("nan"), "above": len(df), "tied": 0, "seats": 0}
    v = df[col].sort_values(ascending=False).iloc[n - 1]
    above = int((df[col] > v).sum())
    tied = int((df[col] == v).sum())
    return {"value": float(v), "above": above, "tied": tied, "seats": n - above}


def split_board(df: pd.DataFrame, n: int = TOP, col: str = "deals") -> Dict[str, List[int]]:
    """Who is in on merit, who is in or out depending on row order, who is out on merit."""
    b = boundary(df, n, col)
    if b["seats"] == 0 or b["tied"] <= b["seats"]:
        cut = df[col] >= b["value"]
        return {"in": sorted(df.rep_id[cut]), "row_order": [], "out": sorted(df.rep_id[~cut])}
    return {
        "in": sorted(df.rep_id[df[col] > b["value"]]),
        "row_order": sorted(df.rep_id[df[col] == b["value"]]),
        "out": sorted(df.rep_id[df[col] < b["value"]]),
    }


def reload_sets(df: pd.DataFrame, method: str, reloads: int, seed: int = 0) -> List[Tuple[int, ...]]:
    """The same rows loaded in `reloads` different orders (a re-ingest, a new partitioning). One sorted set per load."""
    rng = np.random.default_rng(seed)
    out = []
    for _ in range(reloads):
        d = df.iloc[rng.permutation(len(df))].reset_index(drop=True)
        out.append(tuple(sorted(top_n(d, method))))
    return out


def big_board(rows: int, levels: int = 1000, seed: int = 7) -> pd.DataFrame:
    """A leaderboard large enough for DuckDB to sort in parallel. Score has `levels` distinct values, so ties are wide."""
    rng = np.random.default_rng(seed)
    return pd.DataFrame({"id": np.arange(rows), "score": rng.integers(0, levels, rows)})


def repeat_runs(board: pd.DataFrame, runs: int, k: int, threads: int, tiebreak: bool = False) -> int:
    """Same table, same order, same query, run `runs` times. Returns how many distinct answers came back."""
    con = duckdb.connect()
    con.execute(f"SET threads = {threads}")
    con.execute("CREATE TABLE b AS SELECT * FROM board")
    order = "score DESC, id" if tiebreak else "score DESC"
    seen = {tuple(sorted(r[0] for r in con.execute(f"SELECT id FROM b ORDER BY {order} LIMIT {k}").fetchall()))
            for _ in range(runs)}
    con.close()
    return len(seen)


def paginate(board: pd.DataFrame, page: int, pages: int, threads: int, tiebreak: bool = False) -> Dict[str, int]:
    """Page through the top `page * pages` rows with LIMIT/OFFSET, one query per page, as a BI table or an API does."""
    con = duckdb.connect()
    con.execute(f"SET threads = {threads}")
    con.execute("CREATE TABLE b AS SELECT * FROM board")
    order = "score DESC, id" if tiebreak else "score DESC"
    shown: List[int] = []
    for p in range(pages):
        shown += [r[0] for r in con.execute(f"SELECT id FROM b ORDER BY {order} LIMIT {page} OFFSET {p * page}").fetchall()]
    k = page * pages
    cutoff = con.execute(f"SELECT score FROM b ORDER BY score DESC LIMIT 1 OFFSET {k - 1}").fetchone()[0]
    must = set(r[0] for r in con.execute(f"SELECT id FROM b WHERE score > {cutoff}").fetchall())
    con.close()
    truth = must  # every row that beats the last shown place has to appear somewhere in the pages
    return {"shown": len(shown), "distinct": len(set(shown)), "duplicates": len(shown) - len(set(shown)),
            "never_shown": len(truth - set(shown))}
