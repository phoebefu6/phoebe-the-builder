"""Percent change when the base is zero or negative: six conventions, seven real readers, one fictional portfolio.

Every reader is run, not modelled. The portfolio is fictional and seeded."""

from __future__ import annotations

import math
import sqlite3
import warnings
from typing import Any, Callable, Dict, List

import duckdb
import numpy as np
import pandas as pd
import polars as pl

CAP = 10.0  # the 'capped' convention prints at most +/-1000%
CONVENTIONS = {
    "classic": "(new - old) / old",
    "abs_base": "(new - old) / |old|",
    "midpoint": "(new - old) / ((|new| + |old|) / 2)",
    "not_meaningful": "blank when old <= 0",
    "zero_fill": "COALESCE(classic, 0)",
    "capped": "abs base, cut at +/-1000%",
}
READERS = {
    "python": "Python (new - old) / old",
    "numpy": "NumPy (new - old) / old",
    "pandas": "pandas pct_change()",
    "polars": "polars pct_change()",
    "duckdb": "DuckDB (new - old) / old",
    "sqlite_real": "SQLite, REAL columns",
    "sqlite_int": "SQLite, INTEGER columns",
}
CASES = [(40, 50), (0, 50), (0, 0), (-20, 30), (-20, -10), (-20, -40), (50, 0), (1, 50)]
KINDS = ["positive", "loss", "new", "dormant", "small"]
SHARES = [0.62, 0.18, 0.10, 0.03, 0.07]


def convention(name: str, old: Any, new: Any) -> np.ndarray:
    """One convention over arrays. NaN means 'no answer'; classic and abs_base can return +/-inf."""
    o, n = np.asarray(old, dtype=float), np.asarray(new, dtype=float)
    with np.errstate(divide="ignore", invalid="ignore"):
        classic, absb = (n - o) / o, (n - o) / np.abs(o)
        if name == "classic":
            return classic
        if name == "abs_base":
            return absb
        if name == "midpoint":
            return np.where((o == 0) & (n == 0), 0.0, (n - o) / ((np.abs(n) + np.abs(o)) / 2))
        if name == "not_meaningful":
            return np.where(o > 0, classic, np.nan)
        if name == "zero_fill":
            return np.where(np.isfinite(classic), classic, 0.0)
        if name == "capped":
            return np.clip(np.where(np.isnan(absb), 0.0, absb), -CAP, CAP)
    raise KeyError(name)


def show(v: Any) -> str:
    """A reader's raw answer as text: NULL, NaN, inf and errors stay visible."""
    if isinstance(v, str):
        return v
    if v is None:
        return "NULL"
    if isinstance(v, float) and math.isnan(v):
        return "NaN"
    if isinstance(v, float) and math.isinf(v):
        return "+inf" if v > 0 else "-inf"
    return f"{v:+.1%}"


def _python(o: float, n: float) -> Any:
    try:
        return (n - o) / o
    except ZeroDivisionError:
        return "ZeroDivisionError"


def read_pair(old: float, new: float) -> Dict[str, Any]:
    """Ask every real reader for the change from old to new. Returns raw values (float, None or an error name)."""
    o, n = float(old), float(new)
    con = sqlite3.connect(":memory:")
    whole = o == int(o) and n == int(n)
    with warnings.catch_warnings(), np.errstate(divide="ignore", invalid="ignore"):
        warnings.simplefilter("ignore")
        out = {
            "python": _python(o, n),
            "numpy": float((np.float64(n) - np.float64(o)) / np.float64(o)),
            "pandas": float(pd.Series([o, n]).pct_change().iloc[1]),
            "polars": pl.Series([o, n]).pct_change().to_list()[1],
            "duckdb": duckdb.execute("SELECT (?::DOUBLE - ?::DOUBLE) / ?::DOUBLE", [n, o, o]).fetchone()[0],
            "sqlite_real": con.execute("SELECT (? - ?) / ?", (n, o, o)).fetchone()[0],
            "sqlite_int": (con.execute("SELECT (? - ?) / ?", (int(n), int(o), int(o))).fetchone()[0]
                           if whole else "not whole numbers"),
        }
    for k in ("sqlite_real", "sqlite_int"):
        if isinstance(out[k], int):
            out[k] = float(out[k])
    return out


def portfolio(seed: int = 7, lines: int = 300) -> pd.DataFrame:
    """Fictional product lines: profit last year and this year, in whole dollars. Traits and changes use separate
    generators, so changing how profit moves does not redraw which lines are new or loss-making."""
    traits, moves = np.random.default_rng(seed), np.random.default_rng(seed + 1000)
    kind = traits.choice(KINDS, size=lines, p=SHARES)
    size = np.round(traits.lognormal(10.3, 0.9, lines))
    old = np.select([kind == "positive", kind == "loss", kind == "small"],
                    [size, -np.round(size * 0.4), traits.integers(1, 200, lines)], 0.0)
    step = np.select([kind == "positive", kind == "loss", kind == "new", kind == "small"],
                     [size * moves.normal(0.04, 0.25, lines), size * 0.4 * moves.normal(0.10, 0.60, lines),
                      moves.lognormal(9.5, 1.0, lines), moves.lognormal(9.0, 1.0, lines)], 0.0)
    new = np.round(old + step)
    new[(kind == "positive") & (moves.random(lines) < 0.04)] = 0.0  # discontinued
    return pd.DataFrame({"line": [f"L{i:03d}" for i in range(lines)], "kind": kind, "old": old.astype(int),
                         "new": new.astype(int)})


def verdicts(value: np.ndarray, old: Any, new: Any) -> Dict[str, int]:
    """Score a growth column against the direction profit really moved."""
    d = np.sign(np.asarray(new, dtype=float) - np.asarray(old, dtype=float))
    blank, s = np.isnan(value), np.sign(np.nan_to_num(value))
    return {"right": int((~blank & (s == d)).sum()), "wrong_way": int((~blank & (s == -d) & (d != 0)).sum()),
            "says_flat": int((~blank & (s == 0) & (d != 0)).sum()), "blank": int(blank.sum())}


def consistent(old: Any, new: Any, reported: Any, tol: float = 5e-4) -> List[str]:
    """Which conventions could have produced this report column? The report prints 0.1%, hence the tolerance."""
    rep, out = np.asarray(reported, dtype=float), []
    for name in CONVENTIONS:
        v = convention(name, old, new)
        with np.errstate(invalid="ignore"):
            same = (np.isnan(v) & np.isnan(rep)) | (v == rep) | (np.abs(v - rep) <= tol)
        if bool(same.all()):
            out.append(name)
    return out


def top10(value: np.ndarray, pick: Callable[[np.ndarray], np.ndarray] = lambda v: np.argsort(-v, kind="stable")) -> np.ndarray:
    """Row positions of the ten largest values, blanks dropped, ties left in row order."""
    keep = np.flatnonzero(~np.isnan(value))
    return keep[pick(value[keep])][:10]
