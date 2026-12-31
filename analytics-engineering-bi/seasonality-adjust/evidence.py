"""Run every study and write evidence.txt + results.json. Seeded; the same numbers every run."""

from __future__ import annotations

import json
import platform
from typing import Any, Dict, List, Tuple

import explore as E
import numpy as np
import statsmodels

ENDS = np.arange(72, 120)  # 48 month-end closes, January 2023 to December 2026
LABEL = {"raw": "month on month, not adjusted", "yoy": "year on year", "average": "month averages + straight trend",
         "classical": "classical (12-month average)", "stl": "STL", "stl_robust": "STL, robust",
         "stl_calendar": "STL after a weekday correction", "stl_3m": "same, last 3 months against 3 before",
         "oracle": "true pattern and calendar known"}
METHODS = ["average", "classical", "stl", "stl_robust", "stl_calendar"]


def pct(x: Any) -> Any:
    return np.expm1(x)


def run_vintages(d: Dict[str, np.ndarray]) -> Dict[str, np.ndarray]:
    y = d["log_sales"]
    v = {m: E.vintages(y, m, ENDS) for m in METHODS[:4]}
    v["stl_calendar"] = E.vintages(y, "stl", ENDS, d["calendar"])
    return v


def changes(d: Dict[str, np.ndarray], v: Dict[str, np.ndarray]) -> Dict[str, np.ndarray]:
    """What each reader prints for the newest month at each close."""
    y, clean = d["log_sales"], d["level"] + d["noise"]
    c = {"raw": y[:, ENDS] - y[:, ENDS - 1], "yoy": y[:, ENDS] - y[:, ENDS - 12]}
    c.update({m: E.first_change(v[m], ENDS) for m in METHODS})
    a = v["stl_calendar"]
    k = np.arange(len(ENDS))
    mean3 = lambda lag: sum(a[:, k, ENDS - lag - j] for j in range(3)) / 3  # noqa: E731
    c["stl_3m"] = (mean3(0) - mean3(3)) / 3  # per month
    c["oracle"] = clean[:, ENDS] - clean[:, ENDS - 1]
    return c


def study_example(d: Dict[str, np.ndarray], c: Dict[str, np.ndarray], v: Dict[str, np.ndarray]) -> Tuple[List[str], Dict[str, Any]]:
    """One shop, one December in which the underlying level fell."""
    truth = d["level"][:, ENDS] - d["level"][:, ENDS - 1]
    k = len(ENDS) - 1
    fell = np.flatnonzero(truth[:, k] < 0)
    i = int(fell[np.argsort(truth[fell, k])[len(fell) // 2]])  # the median fall, not the widest
    out = [f"  shop {i}, December 2026: the underlying level changed by {pct(truth[i, k]):+.2%}"]
    for m in LABEL:
        out.append(f"  {LABEL[m]:<38} {pct(c[m][i, k]):>+8.2%}")
    dec = np.flatnonzero(ENDS % 12 == 11)
    down = truth[:, dec] < 0
    up_raw = c["raw"][:, dec] > 0
    out.append(f"  over {down.size} Decembers the underlying level fell in {down.mean():.1%}; unadjusted sales rose in "
               f"{up_raw.mean():.1%}")
    return out, {"shop": i, "sales": np.exp(d["log_sales"][i, 60:]).tolist(), "level": np.exp(d["level"][i, 60:]).tolist(),
                 "adjusted": np.exp(v["stl"][i, k, 60:]).tolist()}


def study_direction(d: Dict[str, np.ndarray], c: Dict[str, np.ndarray]) -> List[str]:
    truth = d["level"][:, ENDS] - d["level"][:, ENDS - 1]
    big = np.abs(truth) >= 0.01
    out = [f"  {truth.size:,d} month-end closes; the underlying level moved by 1% or more in {big.mean():.1%} of them",
           "  reader                                   right direction   right when it moved 1%+   typical miss (points)"]
    for m in LABEL:
        ok = np.sign(c[m]) == np.sign(truth)
        miss = "" if m == "yoy" else f"{np.median(np.abs(pct(c[m]) - pct(truth))) * 100:>8.2f}"
        out.append(f"  {LABEL[m]:<38} {ok.mean():>10.1%}          {ok[big].mean():>10.1%}               {miss}")
    up = truth > 0
    out.append(f"  {'always says up':<38} {up.mean():>10.1%}          {up[big].mean():>10.1%}")
    out.append("  year on year compares with a year ago, a different question, so no miss is given")
    return out


def study_calendar(d: Dict[str, np.ndarray]) -> List[str]:
    days = E.weighted_days()
    cal = d["calendar"]
    mom = np.diff(cal)
    p = E.pd.period_range(E.START, periods=E.MONTHS, freq="M")
    out = ["  the same calendar month in different years has different weekdays; no month pattern can hold that",
           f"  weekday effect on a month's sales: {pct(cal.min()):+.2%} ({p[cal.argmin()]}) to {pct(cal.max()):+.2%} ({p[cal.argmax()]})",
           f"  its share of a month-on-month change: typical size {np.median(np.abs(mom)) * 100:.2f} points, "
           f"1 point or more in {(np.abs(mom) >= 0.01).sum()} of {len(mom)} months"]
    ex = [i for i in range(E.MONTHS) if p[i].month == 3 and p[i].year in (2025, 2026)]
    out.append("  weighted selling days in March: " + ", ".join(f"{p[i].year} {days[i]:.2f}" for i in ex))
    return out


def study_revision(v: Dict[str, np.ndarray]) -> Tuple[List[str], None]:
    out = ["  the change first printed at the close, against the change shown for that same month 12 and 24 months later",
           "  reader                                   typical revision, 12 m   24 m (points)   direction flipped after 24 m"]
    k = np.arange(24)
    for m in METHODS:
        a = v[m]
        ch = lambda lag: a[:, k + lag, ENDS[k]] - a[:, k + lag, ENDS[k] - 1]  # noqa: E731
        f, r12, r24 = ch(0), ch(12), ch(24)
        out.append(f"  {LABEL[m]:<38} {np.median(np.abs(r12 - f)) * 100:>12.2f}            {np.median(np.abs(r24 - f)) * 100:>8.2f}"
                   f"            {(np.sign(r24) != np.sign(f)).mean():>10.1%}")
    return out, None


def study_turn() -> List[str]:
    """Level grows 1% a month, then falls 1% a month from a random month in 2024."""
    n, rng = 100, np.random.default_rng(11)
    turn = rng.integers(84, 96, n)
    drift = np.where(np.arange(E.MONTHS)[None, :] < turn[:, None], 0.01, -0.01)
    d = E.make_shops(n=n, seed=12, drift=drift)
    c = changes(d, run_vintages(d))
    out = ["  the level grows 1% a month, then falls 1% a month; a reader calls the turn on two falls in a row",
           "  reader                                   median months to call it   not called within 12   false call in the 12 months before"]
    for m in LABEL:
        two = np.zeros_like(c[m], dtype=bool)
        two[:, 1:] = (c[m][:, 1:] < 0) & (c[m][:, :-1] < 0)
        wait, false = [], []
        for i in range(n):
            t0 = turn[i] - ENDS[0]
            hit = np.flatnonzero(two[i, t0 + 1:])  # both falls are after the turn
            wait.append(hit[0] + 2 if len(hit) else 99)
            false.append(two[i, t0 - 11: t0].any())
        w = np.array(wait)
        out.append(f"  {LABEL[m]:<38} {np.median(w):>12.0f}               {(w > 12).mean():>10.1%}                   {np.mean(false):>10.1%}")
    return out


def study_hides(d: Dict[str, np.ndarray]) -> Tuple[List[str], Dict[str, List[float]]]:
    """The same shops with and without a real change; the difference is what the adjustment does to it."""
    y = d["log_sales"]
    decs = np.array([83, 95, 107, 119])  # Decembers 2023 to 2026
    lift = y.copy()
    lift[:, decs] += np.log(1.2)
    out = ["  a real campaign lifts every December from 2023 by 20%; share of the lift left in the adjusted December, at each close",
           "  reader                                    2023     2024     2025     2026     December 2023 as redrawn in 2026"]
    seen: Dict[str, List[float]] = {}
    for m in METHODS[:4]:
        a, b = E.vintages(lift, m, decs), E.vintages(y, m, decs)
        g = (a - b) / np.log(1.2)
        s = [float(np.median(g[:, k, e])) for k, e in enumerate(decs)]
        seen[m] = s
        out.append(f"  {LABEL[m]:<38}" + "".join(f"{x:>8.1%} " for x in s) + f"          {np.median(g[:, 3, 83]):>8.1%}")
    apr = 87  # April 2024
    shock = y.copy()
    shock[:, apr] += np.log(0.6)
    nxt = np.array([99, 111])
    out.append("  one bad month: April 2024 loses 40% of sales and nothing else changes; false change added to later Aprils")
    out.append("  reader                                    April 2025   April 2026")
    for m in METHODS[:4]:
        g = pct(E.vintages(shock, m, nxt) - E.vintages(y, m, nxt))
        out.append(f"  {LABEL[m]:<38} {np.median(g[:, 0, 99]):>+10.2%}   {np.median(g[:, 1, 111]):>+10.2%}")
    return out, seen


def study_history(d: Dict[str, np.ndarray]) -> List[str]:
    """How much of something new in the newest month reaches the adjusted number."""
    y, lev = d["log_sales"], d["level"]
    ends = np.arange(108, 120, 3)
    truth = lev[:, ends] - lev[:, ends - 1]
    step = np.log(1.1)
    out = ["  the newest month is really 10% higher; share of that rise which reaches the adjusted number at the close",
           "  years of history   month averages   classical      STL   STL, robust      typical miss, STL (points)"]
    for yrs in (3, 4, 5, 7, 9):
        got: Dict[str, float] = {}
        ch = np.empty_like(truth)
        for m in METHODS[:4]:
            g = np.empty_like(truth)
            for i in range(len(y)):
                for k, e in enumerate(ends):
                    w = y[i, e + 1 - 12 * yrs: e + 1]
                    w2 = w.copy()
                    w2[-1] += step
                    a = E.adjust(w, m)
                    g[i, k] = (E.adjust(w2, m)[-1] - a[-1]) / step
                    if m == "stl":
                        ch[i, k] = a[-1] - a[-2]
            got[m] = float(np.median(g))
        out.append(f"  {yrs:>9d}          {got['average']:>10.1%}       {got['classical']:>8.1%}   {got['stl']:>7.1%}     {got['stl_robust']:>7.1%}"
                   f"               {np.median(np.abs(pct(ch) - pct(truth))) * 100:>8.2f}")
    out.append("  a small miss is not better sight: STL's is small because part of anything new is filed as season")
    return out


def build(seed: int = 7) -> Tuple[str, Dict[str, Any]]:
    d = E.make_shops(seed=seed)
    v = run_vintages(d)
    c = changes(d, v)
    s1, example = study_example(d, c, v)
    s6, seen = study_hides(d)
    head = ["Seasonal adjustment: is this growth, or is it December",
            f"Python {platform.python_version()}, NumPy {np.__version__}, statsmodels {statsmodels.__version__}",
            "Fictional data, seeded. 100 shops, 120 months (January 2017 to December 2026), 48 month-end closes each. "
            "Sales = level x month pattern x weekday mix x 1.5% noise.",
            "The level is known, so every reader is scored against it. A reader sees only the sales up to the month it closes."]
    sections = [("One December", s1), ("Which way did the level move this month", study_direction(d, c)),
                ("What a month pattern cannot hold: the weekdays", study_calendar(d)),
                ("The adjusted number changes after it is printed", study_revision(v)[0]),
                ("How long until a turn is called", study_turn()),
                ("What the adjustment hides", s6),
                ("How much of something new gets through", study_history(d))]
    txt = "\n".join(head) + "".join(f"\n\n{i}. {t}\n" + "\n".join(b) for i, (t, b) in enumerate(sections, 1)) + "\n"
    return txt, {"example": example, "december_lift_seen": seen}


if __name__ == "__main__":
    text, res = build()
    open("evidence.txt", "w").write(text)
    json.dump(res, open("results.json", "w"), indent=1)
    print(text)
