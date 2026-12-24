"""One column, many medians: what ten real readers return for the same percentile, and the nine textbook definitions.

The nine definitions are Hyndman and Fan's types 1-9 (1996), computed by NumPy's `method=` argument, except type 3:
NumPy 1.26.4 breaks its exact ties toward the wrong neighbour, so `type3` computes it from the paper. The readers
are DuckDB, SQLite, pandas, polars, Arrow and the Python standard library, run, not modelled.
Columns are fictional ticket resolution times in hours.
"""

from __future__ import annotations

import sqlite3
import statistics
from typing import Dict, List

import duckdb
import numpy as np
import pandas as pd
import polars as pl
import pyarrow as pa
import pyarrow.compute as pc

SMALL: List[float] = [12, 14, 15, 18, 21, 24, 38, 41, 47, 52, 60, 95]  # 12 fictional tickets, hours

TYPES: Dict[int, str] = {1: "inverted_cdf", 2: "averaged_inverted_cdf", 3: "closest_observation",
                         4: "interpolated_inverted_cdf", 5: "hazen", 6: "weibull", 7: "linear",
                         8: "median_unbiased", 9: "normal_unbiased"}

READERS: Dict[str, str] = {
    "duck_cont": "DuckDB  quantile_cont(x, p)",
    "duck_disc": "DuckDB  quantile(x, p)",
    "duck_approx": "DuckDB  approx_quantile(x, p)",
    "sqlite_offset": "SQLite  ORDER BY x LIMIT 1 OFFSET n*p",
    "pandas": "pandas  Series.quantile(p)",
    "polars": "polars  Series.quantile(p)",
    "std_default": "Python  statistics.quantiles(x)",
    "std_inclusive": "Python  statistics.quantiles(inclusive)",
    "arrow": "Arrow   compute.quantile(x, p)",
    "arrow_tdigest": "Arrow   compute.tdigest(x, p)",
}
LOG_SD = 0.8  # spread of the fictional resolution times; the true median is 24 hours
TRUE_MEDIAN = 24.0


def column(rng: np.random.Generator, n: int, scale: float = 1.0) -> np.ndarray:
    return TRUE_MEDIAN * scale * np.exp(LOG_SD * rng.standard_normal(n))


def two_groups(rng: np.random.Generator, n: int) -> np.ndarray:
    """Half quick fixes near 4 hours, half site visits near 50 hours, nothing in between."""
    return np.concatenate([rng.normal(4, 0.5, n // 2), rng.normal(50, 4, n - n // 2)])


def type3(x: np.ndarray, p: float, axis: int = -1) -> np.ndarray:
    """Hyndman-Fan type 3: the observation nearest to position n*p; an exact tie goes to the EVEN position (1-based)."""
    n = np.shape(x)[axis]
    pos = round(n * p - 0.5, 9)
    j = int(np.floor(pos))
    k = j if pos == j and j % 2 == 0 else j + 1
    return np.take(np.sort(x, axis=axis), min(max(k, 1), n) - 1, axis=axis)


def quantile_types(x: np.ndarray, p: float, axis: int = -1) -> Dict[int, np.ndarray]:
    return {t: type3(x, p, axis) if t == 3 else np.quantile(x, p, axis=axis, method=m) for t, m in TYPES.items()}


def by_type(x: np.ndarray, p: float) -> Dict[int, float]:
    return {t: float(v) for t, v in quantile_types(np.asarray(x, dtype=float), p).items()}


def read_all(x: np.ndarray, p: float) -> Dict[str, float]:
    """Ask every reader for the p-quantile (p a whole percent) of one column with no missing values."""
    x = np.asarray(x, dtype=float)
    if len(x) < 2:
        raise ValueError("need at least two values")
    pct = round(p * 100)
    con = duckdb.connect()
    con.register("frame", pd.DataFrame({"x": x}))
    con.execute("SET threads = 1")
    con.execute("CREATE TABLE t AS SELECT x FROM frame")
    out = dict(zip(("duck_cont", "duck_disc", "duck_approx"), con.execute(
        f"SELECT quantile_cont(x, {p}), quantile(x, {p}), approx_quantile(x, {p}) FROM t").fetchone()))
    con.close()
    lite = sqlite3.connect(":memory:")
    lite.execute("CREATE TABLE t (x REAL)")
    lite.executemany("INSERT INTO t VALUES (?)", [(float(v),) for v in x])
    out["sqlite_offset"] = lite.execute(
        f"SELECT x FROM t ORDER BY x LIMIT 1 OFFSET (SELECT COUNT(*) * {pct} / 100 FROM t)").fetchone()[0]
    lite.close()
    out["pandas"] = pd.Series(x).quantile(p)
    out["polars"] = pl.Series(x).quantile(p)
    out["std_default"] = statistics.quantiles(x.tolist(), n=100)[pct - 1]
    out["std_inclusive"] = statistics.quantiles(x.tolist(), n=100, method="inclusive")[pct - 1]
    out["arrow"] = pc.quantile(pa.array(x), q=p)[0].as_py()
    out["arrow_tdigest"] = pc.tdigest(pa.array(x), q=p)[0].as_py()
    return {k: float(out[k]) for k in READERS}


def median_calls(x: np.ndarray) -> Dict[str, float]:
    """The functions actually NAMED median, next to the same library's 50% quantile."""
    x = np.asarray(x, dtype=float)
    s = pl.Series(x)
    duck = duckdb.connect()
    duck.register("frame", pd.DataFrame({"x": x}))
    med, q = duck.execute("SELECT median(x), quantile(x, 0.5) FROM frame").fetchone()
    duck.close()
    return {"polars  median()": float(s.median()), "polars  quantile(0.5)": float(s.quantile(0.5)),
            "DuckDB  median(x)": float(med), "DuckDB  quantile(x, 0.5)": float(q),
            "Python  statistics.median": statistics.median(x.tolist()),
            "Python  statistics.median_low": statistics.median_low(x.tolist()),
            "Python  statistics.median_high": statistics.median_high(x.tolist())}


def nan_medians(x: List[float]) -> Dict[str, float]:
    """Medians of a column holding NaN (not NULL)."""
    con = duckdb.connect()
    con.execute("CREATE TABLE t (x DOUBLE)")
    con.executemany("INSERT INTO t VALUES (?)", [[v] for v in x])
    duck = con.execute("SELECT median(x) FROM t").fetchone()[0]
    con.close()
    return {"NumPy   median": float(np.median(x)), "pandas  median": float(pd.Series(x).median()),
            "Arrow   quantile": pc.quantile(pa.array(x), q=0.5)[0].as_py(), "DuckDB  median": float(duck),
            "polars  median": float(pl.Series(x).median()), "Python  statistics.median": statistics.median(x)}


def decimal_medians(a: str, b: str) -> Dict[str, str]:
    """DuckDB's median of two DECIMAL values, then of the same two as DOUBLE."""
    q = f"SELECT median(v), median(v::DOUBLE) FROM (VALUES ({a}::DECIMAL(10,2)), ({b}::DECIMAL(10,2))) t(v)"
    dec, dbl = duckdb.sql(q).fetchone()
    return {"DECIMAL(10,2)": str(dec), "DOUBLE": f"{dbl:.3f}"}
