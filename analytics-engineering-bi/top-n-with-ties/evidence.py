"""Write evidence.txt and results.json. Every number in the README comes from here. Seeded; the sales team and its
deals are fictional (see explore.py). Engine answers are real: DuckDB, SQLite and pandas were run, not modelled."""

from __future__ import annotations

import json
import platform
import sqlite3
from typing import Any, Dict, List, Tuple

import duckdb
import explore as E
import numpy as np
import pandas as pd

MONTHS = 200
RELOADS = 10
BIG_ROWS = 1_000_000
RUNS = 30


def section_one_month() -> List[str]:
    df = E.make_month(0)
    b = E.boundary(df)
    s = E.split_board(df)
    out = [f"10th place = {b['value']:.0f} deals; {b['above']} reps above it, {b['tied']} tied on it for "
           f"{b['seats']} seats; {len(s['row_order'])} reps in or out by row order"]
    for k, name in E.METHODS.items():
        ids = E.top_n(df, k)
        out.append(f"  {name:46s} {len(ids):3d} rows")
    return out


def months_study() -> Dict[str, Any]:
    rows: Dict[str, List[int]] = {k: [] for k in E.METHODS}
    moved: Dict[str, int] = {k: 0 for k in E.METHODS}
    distinct: Dict[str, List[int]] = {k: [] for k in E.METHODS}
    agree = 0
    split_tie = 0
    swing: List[int] = []
    for m in range(MONTHS):
        df = E.make_month(m)
        s = E.split_board(df)
        swing.append(len(s["row_order"]))
        split_tie += bool(s["row_order"])
        sets = {}
        for k in E.METHODS:
            ids = E.top_n(df, k)
            rows[k].append(len(ids))
            sets[k] = tuple(sorted(ids))
            r = E.reload_sets(df, k, RELOADS, seed=m)
            distinct[k].append(len(set(r)))
            moved[k] += len(set(r)) > 1
        agree += len({sets["duck_limit"], sets["sqlite_limit"], sets["pandas_nlargest"], sets["pandas_head"]}) == 1
    return {"rows": rows, "moved": moved, "distinct": distinct, "agree": agree, "split_tie": split_tie, "swing": swing}


def section_rows(st: Dict[str, Any]) -> List[str]:
    out = [f"{'method':46s} {'mean':>6s} {'min':>4s} {'max':>4s}"]
    for k, name in E.METHODS.items():
        r = st["rows"][k]
        out.append(f"{name:46s} {np.mean(r):6.2f} {min(r):4d} {max(r):4d}")
    return out


def section_reload(st: Dict[str, Any]) -> List[str]:
    out = [f"{'method':46s} {'months moved':>13s} {'mean sets':>10s}"]
    for k, name in E.METHODS.items():
        out.append(f"{name:46s} {st['moved'][k] / MONTHS:12.1%} {np.mean(st['distinct'][k]):10.2f}")
    sw = st["swing"]
    out.append(f"months whose 10th place is a tie that splits: {st['split_tie'] / MONTHS:.1%}; "
               f"reps in or out by row order per month: mean {np.mean(sw):.2f}, max {max(sw)}")
    out.append(f"months where DuckDB LIMIT, SQLite LIMIT, nlargest and head pick the same 10 from one file: "
               f"{st['agree'] / MONTHS:.1%}")
    return out


def section_granularity() -> List[str]:
    out = []
    grains = [("deals (count)", lambda df: df.deals), ("revenue rounded to $1k", lambda df: (df.revenue / 1000).round()),
              ("revenue to the cent", lambda df: df.revenue)]
    for label, fn in grains:
        hits = 0
        for m in range(MONTHS):
            df = E.make_month(m)
            d = pd.DataFrame({"rep_id": df.rep_id, "v": fn(df)})
            hits += bool(E.split_board(d, col="v")["row_order"])
        out.append(f"{label:26s} 10th place split by a tie in {hits / MONTHS:5.1%} of months")
    return out


def section_repeat(board: pd.DataFrame, threads: int) -> List[str]:
    out = []
    for t in (threads, 1):
        for tb in (False, True):
            n = E.repeat_runs(board, RUNS, 100, t, tb)
            out.append(f"threads={t:<2d} tiebreak={'yes' if tb else 'no ':3s} {n:2d} distinct top-100s in {RUNS} runs")
    return out


def section_pages(board: pd.DataFrame, threads: int) -> List[str]:
    out = []
    for t in (threads, 1):
        for tb in (False, True):
            p = E.paginate(board, 100, 20, t, tb)
            out.append(f"threads={t:<2d} tiebreak={'yes' if tb else 'no ':3s} shown {p['shown']}, distinct {p['distinct']}, "
                       f"duplicates {p['duplicates']}, rows that beat the cut never shown {p['never_shown']}")
    return out


def build() -> Tuple[str, Dict[str, Any]]:
    threads = duckdb.connect().execute("SELECT current_setting('threads')").fetchone()[0]
    board = E.big_board(BIG_ROWS)
    st = months_study()
    sections = [
        ("One fictional month (seed 0), 200 reps, 'top 10 by deals'", section_one_month()),
        (f"Rows returned for 'top 10', {MONTHS} months", section_rows(st)),
        (f"Same rows reloaded in {RELOADS} orders per month: share of months whose answer changed", section_reload(st)),
        ("How often 10th place is split by a tie, by the metric's grain", section_granularity()),
        (f"{BIG_ROWS:,} rows, 1,000 score levels: the same query {RUNS} times, same table", section_repeat(board, threads)),
        ("The same board paged 100 at a time with LIMIT/OFFSET, 20 pages", section_pages(board, threads)),
    ]
    env = (f"python {platform.python_version()}, duckdb {duckdb.__version__} (default threads {threads}), "
           f"sqlite {sqlite3.sqlite_version}, pandas {pd.__version__}, numpy {np.__version__}")
    text = "top-n-with-ties evidence (seeded; fictional data, real engines)\n" + env + "\n"
    for i, (title, lines) in enumerate(sections, 1):
        text += f"\n{i}. {title}\n" + "\n".join(lines) + "\n"
    res = {"rows": {k: [int(x) for x in v] for k, v in st["rows"].items()}, "moved": st["moved"],
           "distinct": st["distinct"], "agree": st["agree"], "split_tie": st["split_tie"], "swing": st["swing"],
           "months": MONTHS, "threads": int(threads)}
    return text, res


def main() -> None:
    text, res = build()
    open("evidence.txt", "w").write(text)
    json.dump(res, open("results.json", "w"), indent=1)
    print(text)


if __name__ == "__main__":
    main()
