"""FX conversion timing: one fictional ledger in four currencies, converted to USD by every common rate convention.

Rates are SIMULATED (seeded random walk, no drift, assumed yearly volatility), not market data. The currency codes
are only labels for "a rate near 1", "a rate near 0.007" and so on.
"""

from __future__ import annotations

from typing import Dict, List, Optional, Sequence, Tuple

import duckdb
import numpy as np
import pandas as pd

# code: (USD per unit on day one, assumed yearly volatility, share of invoices)
CCY: Dict[str, Tuple[float, float, float]] = {"EUR": (1.08, 0.07, 0.40), "GBP": (1.27, 0.08, 0.25),
                                              "JPY": (0.0067, 0.10, 0.20), "AUD": (0.66, 0.10, 0.15)}
METHODS = ["spot", "avg", "month_end", "prior_month_end", "payment"]
START = "2025-01-01"
RATE_START = "2024-12-01"  # one month earlier, so January has a prior month-end rate


def make_rates(seed: int = 4, start: str = RATE_START, days: int = 950, vol_scale: float = 1.0) -> pd.DataFrame:
    """Daily USD-per-unit rates, one column per currency. Moves on business days; weekends carry Friday's rate."""
    rng = np.random.default_rng(seed)
    idx = pd.date_range(start, periods=days, freq="D")
    bd = idx.dayofweek < 5
    out = {}
    for code, (r0, vol, _) in CCY.items():
        step = np.where(bd, rng.normal(0, vol * vol_scale / np.sqrt(252), days), 0.0)
        step[0] = 0.0
        out[code] = r0 * np.exp(np.cumsum(step))
    return pd.DataFrame(out, index=idx)


def make_ledger(seed: int = 7, start: str = START, months: int = 24, per_month: int = 400,
                end_loaded: float = 0.0) -> pd.DataFrame:
    """Invoices in local currency. Sales are exactly flat in local terms: every month repeats the same invoices
    (same currencies, same amounts); only the day of the month differs.

    end_loaded is the share of invoices raised in the last three days of the month; the rest are spread evenly.
    """
    rng = np.random.default_rng(seed + 1000)
    codes, shares = list(CCY), np.array([v[2] for v in CCY.values()])
    ccy = rng.choice(codes, per_month, p=shares)
    local = np.round(rng.lognormal(np.log(5000), 0.6, per_month) / np.array([CCY[c][0] for c in ccy]), 2)
    rows = []
    for m in pd.date_range(start, periods=months, freq="MS"):
        n_days = m.days_in_month
        day = np.where(rng.random(per_month) < end_loaded, rng.integers(n_days - 3, n_days, per_month),
                       rng.integers(0, n_days, per_month))
        inv = m + pd.to_timedelta(day, unit="D")
        rows.append(pd.DataFrame({"ccy": ccy, "invoice_date": inv, "local": local,
                                  "pay_date": inv + pd.to_timedelta(30 + rng.integers(0, 31, per_month), unit="D")}))
    df = pd.concat(rows, ignore_index=True)
    df.insert(0, "invoice_id", np.arange(1, len(df) + 1))
    df["month"] = df.invoice_date.dt.to_period("M").dt.to_timestamp()
    return df


def _lookup(rates: pd.DataFrame, dates: pd.Series, ccy: pd.Series) -> np.ndarray:
    return rates.to_numpy()[rates.index.get_indexer(pd.DatetimeIndex(dates)), rates.columns.get_indexer(ccy)]


def month_rates(rates: pd.DataFrame, kind: str = "avg") -> pd.DataFrame:
    """One rate per month and currency. avg = mean over calendar days, avg_bd = mean over business days,
    avg_inv = 1 / mean of the inverse quote, month_end = rate on the last calendar day."""
    key = rates.index.to_period("M").to_timestamp()
    if kind == "avg":
        return rates.groupby(key).mean()
    if kind == "avg_bd":
        keep = rates.index.dayofweek < 5
        return rates[keep].groupby(key[keep]).mean()
    if kind == "avg_inv":
        return 1 / (1 / rates).groupby(key).mean()
    if kind == "month_end":
        return rates.groupby(key).last()
    raise ValueError(kind)


def convert(ledger: pd.DataFrame, rates: pd.DataFrame, method: str, asof: Optional[str] = None) -> pd.Series:
    """USD value of every invoice under one convention. The invoice always belongs to its invoice month."""
    if method == "spot":
        r = _lookup(rates, ledger.invoice_date, ledger.ccy)
    elif method == "payment":
        r = _lookup(rates, ledger.pay_date, ledger.ccy)
    elif method == "constant":
        r = ledger.ccy.map({c: v[0] for c, v in CCY.items()}).to_numpy()
    elif method == "latest":
        day = pd.Timestamp(asof) if asof else rates.index[-1]
        r = _lookup(rates, pd.Series([day] * len(ledger)), ledger.ccy)
    elif method == "prior_month_end":
        r = _lookup(month_rates(rates, "month_end"), ledger.month - pd.DateOffset(months=1), ledger.ccy)
    else:
        r = _lookup(month_rates(rates, method), ledger.month, ledger.ccy)
    return pd.Series(ledger.local.to_numpy() * r, index=ledger.index, name=method)


def monthly(ledger: pd.DataFrame, rates: pd.DataFrame, methods: Sequence[str] = tuple(METHODS)) -> pd.DataFrame:
    """Month by method table of USD revenue."""
    return pd.DataFrame({m: convert(ledger, rates, m).groupby(ledger.month).sum() for m in methods})


def gap_table(t: pd.DataFrame, base: str = "spot") -> pd.DataFrame:
    """Each method against the base: mean and largest absolute monthly gap, and the gap on the whole period."""
    rows = []
    for m in t.columns:
        g = t[m] / t[base] - 1
        rows.append({"method": m, "mean_abs": g.abs().mean(), "max_abs": g.abs().max(),
                     "total": t[m].sum() / t[base].sum() - 1})
    return pd.DataFrame(rows).set_index("method")


def restatement(ledger: pd.DataFrame, rates: pd.DataFrame, after_days: Sequence[int]) -> pd.DataFrame:
    """A dashboard that converts all history at the latest rate: each closed month as read at month-end, then later."""
    rows: List[Dict[str, object]] = []
    for m, part in ledger.groupby("month"):
        close = m + pd.offsets.MonthEnd(0)
        base = convert(part, rates, "latest", str(close.date())).sum()
        for k in after_days:
            day = close + pd.Timedelta(days=k)
            if day <= rates.index[-1]:
                rows.append({"month": m, "k": k, "move": convert(part, rates, "latest", str(day.date())).sum() / base - 1})
    return pd.DataFrame(rows)


def stored_rate_error(ledger: pd.DataFrame, rates: pd.DataFrame, places: int, inverse: bool = False) -> pd.DataFrame:
    """Spot conversion in DuckDB with the rate kept in a DECIMAL(18, places) column, against the full-precision rate.

    inverse=True stores the quote the other way round (units per USD) and divides. Returns, by currency, the error on the total and the worst single invoice."""
    df = ledger[["ccy", "local"]].copy()
    df["rate"] = _lookup(rates, ledger.invoice_date, ledger.ccy)
    con = duckdb.connect()
    con.register("inv", df)
    stored = f"CAST(1 / rate AS DECIMAL(18,{places}))" if inverse else f"CAST(rate AS DECIMAL(18,{places}))"
    usd = f"local / NULLIF({stored}, 0)" if inverse else f"local * {stored}"
    q = con.execute(f"SELECT ccy, SUM({usd}) / SUM(local * rate) - 1 AS err, "
                    f"MAX(ABS({usd} / (local * rate) - 1)) AS worst FROM inv GROUP BY ccy "
                    f"UNION ALL SELECT 'ALL', SUM({usd}) / SUM(local * rate) - 1, "
                    f"MAX(ABS({usd} / (local * rate) - 1)) FROM inv").df()
    return q.set_index("ccy")
