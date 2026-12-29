"""Run every study and write evidence.txt + results.json. Seeded; the same numbers every run."""

from __future__ import annotations

import json
import platform
from typing import Any, Dict, List, Tuple

import duckdb
import explore as E
import numpy as np
import pandas as pd

LABEL = {"spot": "rate on the invoice date", "avg": "monthly average rate", "month_end": "month-end rate",
         "prior_month_end": "prior month-end rate", "payment": "rate on the payment date",
         "avg_bd": "average of business days only", "avg_inv": "average of the inverse quote, flipped back"}
PATHS = 20
AFTER = [7, 30, 90, 180]


def study_gap(led: pd.DataFrame, rates: pd.DataFrame) -> Tuple[List[str], pd.DataFrame]:
    t = E.monthly(led, rates)
    g = E.gap_table(t)
    out = ["  revenue converted at             mean monthly gap   largest month   24-month total"]
    for m in E.METHODS[1:]:
        out.append(f"  {LABEL[m]:<30}   {g.mean_abs[m]:>8.2%}   {g.max_abs[m]:>12.2%}   {g.total[m]:>+12.2%}")
    span = (t.max(axis=1) / t.min(axis=1) - 1)
    out.append(f"  widest spread across the five conventions in one month: {span.max():.2%} "
               f"({span.idxmax():%b %Y}, {t.loc[span.idxmax()].max() - t.loc[span.idxmax()].min():,.0f} USD on "
               f"{t.spot[span.idxmax()]:,.0f})")
    many = np.array([E.gap_table(E.monthly(led, E.make_rates(seed=s))).mean_abs[E.METHODS[1:]].to_numpy()
                     for s in range(100, 100 + PATHS)])
    out.append(f"  over {PATHS} other simulated rate paths, mean monthly gap (lowest to highest path):")
    for i, m in enumerate(E.METHODS[1:]):
        out.append(f"    {LABEL[m]:<30} {many[:, i].min():.2%} to {many[:, i].max():.2%}")
    return out, t


def study_growth(led: pd.DataFrame, rates: pd.DataFrame, t: pd.DataFrame) -> List[str]:
    const = E.convert(led, rates, "constant").groupby(led.month).sum()
    out = [f"  every month repeats the same invoices, so at fixed rates month-on-month growth is "
           f"{const.pct_change().abs().max():.2%} in every month",
           "  revenue converted at             months up   months down   largest rise   largest fall   2026 vs 2025"]
    for m in E.METHODS:
        g = t[m].pct_change().dropna()
        yoy = t[m][t.index.year == 2026].sum() / t[m][t.index.year == 2025].sum() - 1
        out.append(f"  {LABEL[m]:<30}   {int((g > 0).sum()):>7d}   {int((g < 0).sum()):>11d}   {g.max():>+12.2%}"
                   f"   {g.min():>+12.2%}   {yoy:>+12.2%}")
    sp, me = t.spot.pct_change().dropna(), t.month_end.pct_change().dropna()
    out.append(f"  invoice-date and month-end conversion disagree on the direction of the month in "
               f"{int((np.sign(sp) != np.sign(me)).sum())} of {len(sp)} months; largest gap between them "
               f"{(sp - me).abs().max() * 100:.2f} pp")
    g = t[E.METHODS[:4]].pct_change().dropna()
    mixed = int(((g > 0).any(axis=1) & (g < 0).any(axis=1)).sum())
    out.append(f"  the four booking conventions do not all agree on the direction in {mixed} of {len(g)} months")
    return out


def study_latest(led: pd.DataFrame, rates: pd.DataFrame) -> Tuple[List[str], Dict[str, Any]]:
    r = E.restatement(led, rates, AFTER)
    out = ["  closed month read again after   mean move   largest   months moved 1% or more"]
    for k in AFTER:
        mv = r.move[r.k == k]
        out.append(f"  {k:>4d} days                      {mv.abs().mean():>8.2%}   {mv.abs().max():>7.2%}"
                   f"   {int((mv.abs() >= 0.01).sum()):>8d} of {len(mv)}")
    y25 = led[led.invoice_date.dt.year == 2025]
    days = pd.date_range("2025-12-31", "2026-12-31", freq="D")
    wide = rates.loc[days, list(E.CCY)].to_numpy() @ y25.groupby("ccy").local.sum()[list(E.CCY)].to_numpy()
    out.append(f"  full-year 2025, read on each day of 2026: {wide.min():,.0f} to {wide.max():,.0f} USD, "
               f"a range of {wide.max() / wide.min() - 1:.2%}; on 31 Dec 2025 it read {wide[0]:,.0f}")
    out.append(f"  the 2025 figure changed from the day before on {int((np.diff(wide) != 0).sum())} of {len(wide) - 1} days")
    return out, {"days": [d.strftime("%Y-%m-%d") for d in days], "y2025": wide.tolist()}


def study_billing(rates: pd.DataFrame) -> List[str]:
    out = ["  invoices raised in last 3 days   monthly average   month-end   prior month-end   (mean monthly gap to invoice-date rate)"]
    for share in (0.0, 0.3, 0.6, 0.9):
        g = E.gap_table(E.monthly(E.make_ledger(end_loaded=share), rates)).mean_abs
        out.append(f"  {share:>6.0%}                           {g.avg:>8.2%}   {g.month_end:>9.2%}   {g.prior_month_end:>12.2%}")
    return out


def study_average(led: pd.DataFrame, rates: pd.DataFrame) -> List[str]:
    t = E.monthly(led, rates, ["avg", "avg_bd", "avg_inv"])
    out = ["  definition of the monthly average       mean monthly gap to the calendar-day average   largest"]
    for m in ("avg_bd", "avg_inv"):
        g = (t[m] / t.avg - 1).abs()
        out.append(f"  {LABEL[m]:<40}   {g.mean():>10.4%}   {g.max():>24.4%}")
    return out


def study_payment(led: pd.DataFrame, rates: pd.DataFrame) -> List[str]:
    spot, pay = E.convert(led, rates, "spot"), E.convert(led, rates, "payment")
    d = pay / spot - 1
    m = (pay.groupby(led.month).sum() / spot.groupby(led.month).sum() - 1)
    out = [f"  invoices paid 30 to 60 days after the invoice date ({len(led):,d} invoices)",
           f"  cash received against revenue booked on the invoice date: {pay.sum() - spot.sum():+,.0f} USD "
           f"({pay.sum() / spot.sum() - 1:+.2%} of {spot.sum():,.0f})",
           f"  invoices settled more than 1% away from the booked value: {(d.abs() > 0.01).mean():.1%}; "
           f"more than 3% away: {(d.abs() > 0.03).mean():.1%}; largest {d.abs().max():.2%}",
           f"  by month the difference runs from {m.min():+.2%} ({m.idxmin():%b %Y}) to {m.max():+.2%} ({m.idxmax():%b %Y})"]
    return out


def study_vol(led: pd.DataFrame) -> List[str]:
    out = ["  volatility   monthly average   month-end   payment date   closed month re-read at 90 days"]
    for s in (0.5, 1.0, 2.0):
        r = E.make_rates(vol_scale=s)
        g = E.gap_table(E.monthly(led, r)).mean_abs
        re = E.restatement(led, r, [90]).move.abs().mean()
        out.append(f"  x{s:<4}        {g.avg:>8.2%}   {g.month_end:>9.2%}   {g.payment:>10.2%}   {re:>12.2%}")
    return out


def study_stored(led: pd.DataFrame, rates: pd.DataFrame) -> List[str]:
    out = ["  rate column                          EUR        GBP        JPY        AUD      all   worst JPY invoice"]
    for inverse, places in ((False, 2), (False, 4), (False, 6), (True, 2), (True, 4)):
        e = E.stored_rate_error(led, rates, places, inverse)
        name = f"{'units per USD' if inverse else 'USD per unit'}, DECIMAL(18,{places})"
        out.append(f"  {name:<32}" + "".join(f"  {e.err[c]:>+8.3%}" for c in ("EUR", "GBP", "JPY", "AUD", "ALL"))
                   + f"   {e.worst['JPY']:>8.3%}")
    return out


def build() -> Tuple[str, Dict[str, Any]]:
    led, rates = E.make_ledger(), E.make_rates()
    s1, t = study_gap(led, rates)
    s3, latest = study_latest(led, rates)
    spot = E.convert(led, rates, "spot")
    head = ["FX conversion timing: revenue moved after the close",
            f"Python {platform.python_version()}, DuckDB {duckdb.__version__}, pandas {pd.__version__}, NumPy {np.__version__}",
            f"Fictional ledger, {len(led):,d} invoices over {led.month.nunique()} months (Jan 2025 to Dec 2026), "
            f"{spot.sum():,.0f} USD at invoice-date rates. Every month repeats the same invoices, so local sales are exactly flat.",
            "Rates are SIMULATED, not market data: a seeded random walk with no drift and assumed yearly volatility of "
            "7% (EUR), 8% (GBP), 10% (JPY, AUD). Currency codes are labels.",
            "There is no single true USD figure. Every gap is measured against the invoice-date rate."]
    sections = [("The same ledger under five conventions", s1), ("Growth of a flat business", study_growth(led, rates, t)),
                ("A dashboard that converts history at today's rate", s3),
                ("When in the month the invoices are raised", study_billing(rates)),
                ("Which monthly average?", study_average(led, rates)),
                ("Booked on the invoice date, paid later", study_payment(led, rates)),
                ("Calmer and wilder currencies", study_vol(led)),
                ("How the rate is stored (DuckDB DECIMAL)", study_stored(led, rates))]
    txt = "\n".join(head) + "".join(f"\n\n{i}. {title}\n" + "\n".join(body) for i, (title, body) in enumerate(sections, 1)) + "\n"
    payload = {"months": [m.strftime("%Y-%m") for m in t.index], "table": {c: t[c].tolist() for c in t.columns},
               "latest": latest}
    return txt, payload


if __name__ == "__main__":
    text, res = build()
    open("evidence.txt", "w").write(text)
    json.dump(res, open("results.json", "w"), indent=1)
    print(text)
