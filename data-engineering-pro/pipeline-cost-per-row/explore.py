"""Which pipeline is expensive? Eight fictional pipelines billed run by run for 180 days on a per-second warehouse, then
ranked by six unit-cost metrics and scored against what could actually be saved.

The money is a MODEL on simulated run durations: every rate and throughput is in ASSUMPTIONS, and nothing here was
measured on a real warehouse. Seeded: Generator(233) for the headline, seeds 1-10 for stability.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

import numpy as np

ASSUMPTIONS: Dict[str, float] = {
    "usd_per_credit": 3.0,  # list price of a standard-edition credit, on-demand
    "credits_per_hour": 1.0,  # the smallest warehouse
    "min_billed_s": 60.0,  # billing minimum each time the warehouse resumes
    "auto_suspend_s": 60.0,  # idle seconds billed before it suspends
    "startup_s": 4.0,  # compile + queue per run
    "scan_rows_per_s": 2_000_000.0,
    "write_rows_per_s": 400_000.0,
    "lookback_days": 3.0,  # incremental runs re-read this many days to catch late rows
    "days": 180.0,
    "window": 30.0,  # metrics are read over the last 30 days
}

# rows0: table size on day 1; new: rows arriving per day; runs: refreshes per day; need: refreshes per day the readers
# actually need; reads: reads per day by people or jobs downstream; fail: share of runs that fail and are re-run;
# can_incr: whether the data allows an incremental load (a ledger with late restatements does not).
PIPELINES: Dict[str, Dict[str, Any]] = {
    "orders (full rebuild)": dict(mode="full", rows0=40e6, new=250e3, runs=24, need=24, reads=60, fail=0.02, can_incr=True),
    "orders (incremental)": dict(mode="incr", rows0=40e6, new=250e3, runs=24, need=24, reads=60, fail=0.02, can_incr=True),
    "clickstream": dict(mode="incr", rows0=900e6, new=6e6, runs=24, need=24, reads=400, fail=0.01, can_incr=True),
    "fx rates": dict(mode="incr", rows0=2e5, new=300, runs=288, need=24, reads=12, fail=0.01, can_incr=True),
    "customer dim (merge)": dict(mode="merge", rows0=9e6, new=30e3, runs=24, need=4, reads=8, fail=0.02, can_incr=True),
    "legacy KPI report": dict(mode="full", rows0=3e6, new=10e3, runs=24, need=0, reads=0, fail=0.05, can_incr=True),
    "ML features": dict(mode="full", rows0=25e6, new=150e3, runs=4, need=1, reads=2, fail=0.03, can_incr=True),
    "finance ledger": dict(mode="full", rows0=6e6, new=20e3, runs=6, need=6, reads=25, fail=0.02, can_incr=False),
}

METRICS = ["total cost", "cost per row loaded", "cost per table row", "cost per new row", "cost per refresh",
           "cost per read"]


def usd_per_s(a: Dict[str, float]) -> float:
    return a["usd_per_credit"] * a["credits_per_hour"] / 3600.0


def run_seconds(mode: str, table: float, new: float, a: Dict[str, float]) -> Dict[str, float]:
    """Seconds of work and rows written for one refresh. full rewrites the table; incr reads the lookback and appends;
    merge reads the whole target to find matches and rewrites what changed."""
    if mode == "full":
        scan, write = table, table
    elif mode == "incr":
        scan, write = new * a["lookback_days"], new
    else:
        scan, write = table + new, new
    return {"work": a["startup_s"] + scan / a["scan_rows_per_s"] + write / a["write_rows_per_s"], "loaded": write}


def billed(work: float, runs: int, a: Dict[str, float]) -> float:
    """Seconds billed for one run: the work plus the idle tail, never less than the minimum. When runs come faster than a
    run plus its tail, the warehouse never suspends and the day is billed solid."""
    return min(max(work + a["auto_suspend_s"], a["min_billed_s"]), 86400.0 / runs)


def simulate(p: Dict[str, Any], seed: int = 233, a: Optional[Dict[str, float]] = None, days: Optional[int] = None,
             mode: Optional[str] = None, runs: Optional[int] = None) -> Dict[str, Any]:
    """Day-by-day bill for one pipeline. Returns per-day cost, rows loaded, table rows and new rows."""
    a = a or ASSUMPTIONS
    mode, runs = mode or p["mode"], p["runs"] if runs is None else runs
    days = days or int(a["days"])
    rng = np.random.default_rng(seed)
    table = p["rows0"]
    out = {k: np.zeros(days) for k in ("usd", "loaded", "table", "new", "runs")}
    if runs == 0:
        return out
    for d in range(days):
        new_day = p["new"] * rng.lognormal(0, 0.2)
        attempts = runs + rng.binomial(runs, p["fail"])
        cost = loaded = 0.0
        for _ in range(attempts):
            r = run_seconds(mode, table, new_day / runs, a)
            w = r["work"] * rng.lognormal(0, 0.1)
            cost += billed(w, runs, a) * usd_per_s(a)
            loaded += r["loaded"]
        table += new_day
        out["usd"][d], out["loaded"][d], out["table"][d], out["new"][d], out["runs"][d] = cost, loaded, table, new_day, attempts
    return out


def metrics(p: Dict[str, Any], sim: Dict[str, Any], a: Optional[Dict[str, float]] = None) -> Dict[str, float]:
    a = a or ASSUMPTIONS
    w = slice(-int(a["window"]), None)
    usd = float(sim["usd"][w].sum())
    reads = p["reads"] * a["window"]
    return {
        "total cost": usd,
        "cost per row loaded": usd / max(sim["loaded"][w].sum(), 1.0) * 1e6,
        "cost per table row": usd / max(sim["table"][-1], 1.0) * 1e6,
        "cost per new row": usd / max(sim["new"][w].sum(), 1.0) * 1e6,
        "cost per refresh": usd / max(sim["runs"][w].sum(), 1.0),
        "cost per read": usd / reads if reads else float("inf"),
    }


def best_fix(name: str, p: Dict[str, Any], seed: int = 233, a: Optional[Dict[str, float]] = None) -> Dict[str, Any]:
    """The cheapest version the readers would accept: switch off if nobody reads it, refresh only as often as needed,
    and go incremental where the data allows."""
    a = a or ASSUMPTIONS
    if p["reads"] == 0 or p["need"] == 0:
        return {"fix": "switch it off", "sim": simulate(p, seed, a, runs=0)}
    mode = "incr" if p["can_incr"] and p["mode"] == "full" else p["mode"]
    runs = min(p["runs"], p["need"])
    steps = []
    if mode != p["mode"]:
        steps.append("go incremental")
    if runs < p["runs"]:
        steps.append(f"refresh {runs}x a day, not {p['runs']}x")
    return {"fix": " + ".join(steps) or "nothing to fix", "sim": simulate(p, seed, a, mode=mode, runs=runs)}


def ranks(x: List[float]) -> np.ndarray:
    """Average ranks (1 = largest), ties shared; inf counts as largest."""
    v = np.array(x, dtype=float)
    order = (-v).argsort(kind="stable")
    r = np.empty(len(v))
    r[order] = np.arange(1, len(v) + 1)
    for val in set(v.tolist()):
        idx = np.where(v == val)[0]
        r[idx] = r[idx].mean()
    return r


def spearman(x: List[float], y: List[float]) -> float:
    rx, ry = ranks(x), ranks(y)
    if len(rx) < 2 or rx.std() == 0 or ry.std() == 0:
        return float("nan")  # one pipeline, or every value tied: no order to compare
    return float(np.corrcoef(rx, ry)[0, 1])


def study(seed: int = 233, pipelines: Optional[Dict[str, Dict[str, Any]]] = None,
          a: Optional[Dict[str, float]] = None) -> Dict[str, Any]:
    """Every pipeline: its six metrics, its best fix and the money that fix saves over the window."""
    a = a or ASSUMPTIONS
    pipelines = pipelines or PIPELINES
    rows: Dict[str, Any] = {}
    for i, (n, p) in enumerate(pipelines.items()):
        sim = simulate(p, seed + 1000 * i, a)
        m = metrics(p, sim, a)
        fx = best_fix(n, p, seed + 1000 * i, a)
        saved = m["total cost"] - float(fx["sim"]["usd"][-int(a["window"]):].sum())
        rows[n] = {"m": m, "fix": fx["fix"], "saved": saved, "sim": sim}
    names = list(rows)
    saved = [rows[n]["saved"] for n in names]
    score = {}
    for k in METRICS:
        vals = [rows[n]["m"][k] for n in names]
        top = names[int(np.argmax(vals))]
        top3 = [names[i] for i in ranks(vals).argsort()[:3]]
        score[k] = {"rho": spearman(vals, saved), "names": top,
                    "top3_share": sum(rows[n]["saved"] for n in top3) / sum(saved) if sum(saved) else float("nan")}
    return {"rows": rows, "score": score, "true_top": names[int(np.argmax(saved))]}
