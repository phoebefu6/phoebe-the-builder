"""Approximate distinct counts in practice: two real readers and a hand-written HyperLogLog, scored against the exact
count of the same rows.

Every reader is run, not modelled. All ids are random and fictional; the exact count always comes from
COUNT(DISTINCT) on the same table."""

from __future__ import annotations

import math
from typing import Dict, List

import duckdb
import numpy as np
import polars as pl

READERS = {
    "duckdb": "DuckDB approx_count_distinct()",
    "polars": "polars approx_n_unique()",
}
HAND_P = [6, 10, 14]  # the hand-written sketch is run with 64, 1,024 and 16,384 registers
MASK = np.uint64(0xFFFFFFFFFFFFFFFF)


def theory(p: int) -> float:
    """The textbook relative standard error of HyperLogLog with 2**p registers."""
    return 1.04 / math.sqrt(2 ** p)


def splitmix64(x: np.ndarray) -> np.ndarray:
    """A plain 64-bit mixer, so the hand-written sketch does not depend on any library's hash."""
    with np.errstate(over="ignore"):
        z = (x.astype(np.uint64) + np.uint64(0x9E3779B97F4A7C15)) & MASK
        z = ((z ^ (z >> np.uint64(30))) * np.uint64(0xBF58476D1CE4E5B9)) & MASK
        z = ((z ^ (z >> np.uint64(27))) * np.uint64(0x94D049BB133111EB)) & MASK
        return z ^ (z >> np.uint64(31))


def hll(ids: np.ndarray, p: int) -> float:
    """HyperLogLog as in the 2007 paper: 2**p registers, harmonic mean, linear counting for small counts."""
    m = 2 ** p
    h = splitmix64(np.asarray(ids))
    reg = (h >> np.uint64(64 - p)).astype(np.int64)
    rest = (h << np.uint64(p)) & MASK
    # rank = position of the first 1 bit in the remaining 64 - p bits
    lead = np.where(rest == 0, 64 - p, 63 - np.floor(np.log2(np.maximum(rest, 1).astype(np.float64))).astype(np.int64))
    rank = np.minimum(lead, 64 - p) + 1
    registers = np.zeros(m, dtype=np.int64)
    np.maximum.at(registers, reg, rank)
    alpha = {16: 0.673, 32: 0.697, 64: 0.709}.get(m, 0.7213 / (1 + 1.079 / m))
    raw = alpha * m * m / float(np.sum(2.0 ** -registers))
    zeros = int((registers == 0).sum())
    if raw <= 2.5 * m and zeros:
        return m * math.log(m / zeros)
    return raw


def fresh_ids(rng: np.random.Generator, n: int) -> np.ndarray:
    """n random 62-bit ids. Collisions are possible in principle, so truth is always counted, never assumed."""
    return rng.integers(0, 2 ** 62, size=n, dtype=np.int64)


def table(groups: List[np.ndarray]) -> pl.DataFrame:
    """One long table (g, id) from a list of id arrays, one group per array."""
    g = np.concatenate([np.full(len(a), i, dtype=np.int32) for i, a in enumerate(groups)])
    return pl.DataFrame({"g": g, "id": np.concatenate(groups)})


def count_groups(t: pl.DataFrame, threads: int = 0) -> pl.DataFrame:
    """Exact and approximate distinct ids per group, from both real readers. Columns: g, exact, duckdb, polars."""
    con = duckdb.connect()
    if threads:
        con.execute(f"SET threads = {int(threads)}")
    con.register("t", t.to_arrow())
    duck = con.execute("SELECT g, COUNT(DISTINCT id) AS exact, approx_count_distinct(id) AS duckdb "
                       "FROM t GROUP BY g ORDER BY g").pl()
    con.close()
    pol = t.group_by("g").agg(pl.col("id").approx_n_unique().alias("polars")).sort("g")
    return duck.join(pol, on="g").with_columns(pl.col("exact", "duckdb", "polars").cast(pl.Int64))


def count_one(ids: np.ndarray) -> Dict[str, int]:
    row = count_groups(table([np.asarray(ids)])).row(0, named=True)
    return {k: int(row[k]) for k in ("exact", "duckdb", "polars")}


def rel_err(est: np.ndarray, exact: np.ndarray) -> np.ndarray:
    return np.asarray(est, dtype=float) / np.asarray(exact, dtype=float) - 1.0


def summary(err: np.ndarray) -> Dict[str, float]:
    """Bias, spread and tails of a set of relative errors."""
    a = np.abs(err)
    return {"bias": float(err.mean()), "sd": float(err.std(ddof=1)), "worst": float(a.max()),
            "within_2": float((a <= 0.02).mean()), "within_10": float((a <= 0.10).mean())}


def two_weeks(rng: np.random.Generator, base: int, growth: float, retained: float) -> List[np.ndarray]:
    """Last week's and this week's visitor ids. `retained` is the share of last week's visitors who come back."""
    last = fresh_ids(rng, base)
    n_this = int(round(base * (1 + growth)))
    keep = int(round(base * retained))
    this = np.concatenate([last[:keep], fresh_ids(rng, n_this - keep)])
    return [last, this]
