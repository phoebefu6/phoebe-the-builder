"""Seasonal adjustment readers, and a fictional shop whose underlying level is known.

log sales = level + month pattern + weekday mix of the month + noise. Every reader sees only the sales up to the
month being closed. All data is fictional and seeded.
"""

from __future__ import annotations

from typing import Any, Callable, Dict, Optional, Tuple

import numpy as np
import pandas as pd
from statsmodels.tsa.seasonal import STL

START, MONTHS = "2017-01", 120  # January 2017 to December 2026
PATTERN = np.array([-0.12, -0.10, -0.02, 0.00, 0.02, -0.03, -0.06, -0.05, 0.00, 0.03, 0.10, 0.23])
DAY_WEIGHT = np.array([0.80, 0.80, 0.85, 0.95, 1.20, 1.40, 1.00])  # Monday to Sunday, mean 1.0


def weighted_days(start: str = START, months: int = MONTHS) -> np.ndarray:
    """Selling days in each month, each day counted at its usual share of the week."""
    p = pd.period_range(start, periods=months, freq="M")
    d = pd.date_range(p[0].start_time, p[-1].end_time.normalize(), freq="D")
    w = pd.Series(DAY_WEIGHT[d.dayofweek], index=d.to_period("M"))
    return w.groupby(level=0).sum().to_numpy()


def calendar_effect(start: str = START, months: int = MONTHS) -> np.ndarray:
    """Log effect of the weekday mix and leap days, after removing each calendar month's own average."""
    x = np.log(weighted_days(start, months))
    m = np.arange(months) % 12
    return x - np.array([x[m == k].mean() for k in range(12)])[m]


def make_shops(n: int = 100, seed: int = 7, noise: float = 0.015, months: int = MONTHS,
               drift: Optional[np.ndarray] = None) -> Dict[str, np.ndarray]:
    """Fictional shops: level growth wanders slowly around +0.3% a month; the month pattern varies by shop."""
    rng = np.random.default_rng(seed)
    if drift is None:
        g = np.zeros((n, months))
        e = rng.normal(0, 0.01, (n, months))
        g[:, 0] = e[:, 0]
        for t in range(1, months):
            g[:, t] = 0.8 * g[:, t - 1] + 0.6 * e[:, t]
        drift = g + 0.003
    level = np.log(1000.0) + np.cumsum(drift, axis=1)
    season = PATTERN * rng.uniform(0.7, 1.3, (n, 1)) + rng.normal(0, 0.02, (n, 12))
    season = season - season.mean(axis=1, keepdims=True)
    s = season[:, np.arange(months) % 12]
    cal = calendar_effect(months=months)
    eps = rng.normal(0, noise, (n, months))
    return {"log_sales": level + s + cal + eps, "level": level, "season": s, "calendar": cal, "noise": eps}


def adjust_average(y: np.ndarray) -> np.ndarray:
    """Straight-line trend plus one fixed effect per calendar month, least squares on logs."""
    t = np.arange(len(y))
    x = np.column_stack([t / 12.0, np.eye(12)[t % 12]])
    b = np.linalg.lstsq(x, y, rcond=None)[0]
    f = b[1:] - b[1:].mean()
    return y - f[t % 12]


def adjust_classical(y: np.ndarray) -> np.ndarray:
    """Ratio to a centred 12-month average, averaged by calendar month (textbook method)."""
    k = np.r_[0.5, np.ones(11), 0.5] / 12
    r = np.full(len(y), np.nan)
    r[6:-6] = y[6:-6] - np.convolve(y, k, mode="valid")
    m = np.arange(len(y)) % 12
    f = np.array([np.nanmean(r[m == j]) for j in range(12)])
    return y - (f - f.mean())[m]


def adjust_stl(y: np.ndarray, robust: bool = False, seasonal: int = 7) -> np.ndarray:
    return y - STL(y, period=12, seasonal=seasonal, robust=robust).fit().seasonal


ADJUSTERS: Dict[str, Callable[[np.ndarray], np.ndarray]] = {
    "average": adjust_average,
    "classical": adjust_classical,
    "stl": adjust_stl,
    "stl_robust": lambda y: adjust_stl(y, robust=True),
}


def adjust(y: np.ndarray, method: str, calendar: Optional[np.ndarray] = None) -> np.ndarray:
    """Adjusted log series. Needs two full years, no gaps, no zeros."""
    y = np.asarray(y, dtype=float)
    if len(y) < 25:
        raise ValueError("need at least 25 months: two full years plus the month being read")
    if not np.isfinite(y).all():
        raise ValueError("a month is missing, zero or negative; logs have no answer there")
    return ADJUSTERS[method](y if calendar is None else y - calendar[: len(y)])


def vintages(y: np.ndarray, method: str, ends: np.ndarray, calendar: Optional[np.ndarray] = None) -> np.ndarray:
    """v[i, k, t]: adjusted value of month t for shop i, using only sales up to month ends[k]."""
    v = np.full((len(y), len(ends), y.shape[1]), np.nan)
    for i in range(len(y)):
        for k, e in enumerate(ends):
            v[i, k, : e + 1] = adjust(y[i, : e + 1], method, calendar)
    return v


def first_change(v: np.ndarray, ends: np.ndarray) -> np.ndarray:
    """Month-on-month change of the newest month in every vintage."""
    k = np.arange(len(ends))
    return v[:, k, ends] - v[:, k, ends - 1]


def read_series(sales: np.ndarray, start: str) -> Tuple[pd.DataFrame, Dict[str, Any]]:
    """What each reader says about the newest month of one series (used by the app)."""
    sales = np.asarray(sales, dtype=float)
    if (sales <= 0).any() or not np.isfinite(sales).all():
        raise ValueError("a month is missing, zero or negative; logs have no answer there")
    y = np.log(sales)
    # the calendar effect needs whole years to average over; use ten years around the data
    p0 = pd.Period(start, freq="M")
    span = max(len(y), 120)
    m = (np.arange(span)) % 12
    x = np.log(weighted_days(start, span))
    cal = x - np.array([x[m == k].mean() for k in range(12)])[m]
    adj = {k: adjust(y, k) for k in ADJUSTERS}
    adj["stl_calendar"] = adjust(y, "stl", cal)
    out = {k: float(np.expm1(v[-1] - v[-2])) for k, v in adj.items()}
    z = adj["stl_calendar"]
    out["stl_3m"] = float(np.expm1((z[-3:].mean() - z[-6:-3].mean()) / 3))  # per month
    out = {"raw_mom": float(np.expm1(y[-1] - y[-2])), "yoy": float(np.expm1(y[-1] - y[-13])), **out}
    frame = pd.DataFrame({k: np.exp(v) for k, v in adj.items()},
                         index=pd.period_range(p0, periods=len(y), freq="M").to_timestamp())
    frame.insert(0, "sales", sales)
    return frame, out
