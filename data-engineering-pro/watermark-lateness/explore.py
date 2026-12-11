"""watermark-lateness: one day of courier events through eight watermark strategies, scored against the truth.

Fictional food-delivery app, seeded. Each event has an event time (when the delivery completed), a region (= the
input partition), an order value in cents and an arrival time at the stream processor. Three ordinary hazards:

- offline couriers: 5% of events come from couriers working underground (car parks, subway), whose app queues events
  until it reconnects (60% of their events delayed, exponential mean 10 min, capped at 2 h);
- producer stall: region 1's producer buffers 18:00-18:25 (dinner peak) and flushes it, in order, at 18:25;
- idle partition: region 3 closes 01:00-06:00, so its partition carries no events at all.

Windows are 5-minute tumbling windows on event time; each strategy publishes revenue per window. The watermark
semantics follow the documented behaviour of the engines (global max event time minus a delay, as Spark's
withWatermark; minimum over input partitions with an optional idleness timeout, as Flink/Beam), simulated here, not
run on the engines. Vectorised: every watermark is a cumulative max over the arrival-ordered log.
"""

from __future__ import annotations

from typing import Any, Dict, Optional, Tuple

import numpy as np

DAY, W, P = 86_400, 300, 4
STALL = (18 * 3600, 18 * 3600 + 25 * 60)
CLOSED = (1 * 3600, 6 * 3600)
HAZARDS = ("offline couriers", "producer stall", "idle partition")
# name: (kind, delay L seconds, idleness timeout seconds or None, allowed lateness seconds)
STRATEGIES: Dict[str, Tuple[str, int, Optional[int], int]] = {
    "processing-time windows": ("proc", 0, None, 0),
    "global watermark, 10 s": ("global", 10, None, 0),
    "global watermark, 2 min": ("global", 120, None, 0),
    "global watermark, 30 min": ("global", 1800, None, 0),
    "per-partition min, 2 min": ("min", 120, None, 0),
    "per-partition min, 2 min, idle 1 min": ("min", 120, 60, 0),
    "per-partition min + idle + 2 h updates": ("min", 120, 60, 7200),
    "nightly batch at 01:00": ("batch", 0, None, 0),
}


def make_events(rng: np.random.Generator, hazards: Tuple[str, ...] = HAZARDS, n: int = 60_000) -> Dict[str, np.ndarray]:
    """Event times follow a lunch + dinner day; arrival = event time + network delay + any hazard delay."""
    h = np.arange(DAY // 60) / 60
    w = 0.15 + np.exp(-((h - 12.5) ** 2) / 1.5) + 1.4 * np.exp(-((h - 19.0) ** 2) / 2.0)
    minute = rng.choice(len(w), size=n, p=w / w.sum())
    et = minute * 60 + rng.integers(0, 60, n)
    region = rng.choice(P, size=n, p=[0.3, 0.3, 0.25, 0.15])
    if "idle partition" in hazards:
        keep = ~((region == 3) & (et >= CLOSED[0]) & (et < CLOSED[1]))
        et, region = et[keep], region[keep]
    n = len(et)
    value = np.round(rng.lognormal(np.log(2400), 0.45, n)).astype(np.int64)
    under = rng.random(n) < 0.05
    delay = np.minimum(rng.lognormal(np.log(1.5), 1.0, n), 60.0)
    if "offline couriers" in hazards:
        off = under & (rng.random(n) < 0.6)
        delay = delay + off * np.minimum(rng.exponential(600, n), 7200)
    arr = et + delay
    if "producer stall" in hazards:
        s = (region == 1) & (et >= STALL[0]) & (et < STALL[1])
        arr = np.where(s, np.maximum(arr, STALL[1] + (et - STALL[0]) / 10_000), arr)  # buffer flushed in order
        after = (region == 1) & (et >= STALL[1])
        arr = np.where(after, np.maximum(arr, STALL[1] + 0.2), arr)  # live events queue behind the buffer
    o = np.argsort(arr, kind="stable")
    return {"et": et[o], "arr": arr[o], "region": region[o], "value": value[o], "under": under[o]}


def watermark(ev: Dict[str, np.ndarray], kind: str, L: int, idle: Optional[int]) -> np.ndarray:
    """Watermark after each arrival (monotone, as engines emit it)."""
    et, arr, reg = ev["et"].astype(float), ev["arr"], ev["region"]
    if kind == "global":
        return np.maximum.accumulate(et) - L
    n = len(et)
    pm = np.full((P, n), -np.inf)
    last = np.full((P, n), -np.inf)
    idx = np.arange(n)
    for p in range(P):
        m = reg == p
        pm[p, m] = et[m]
        pm[p] = np.maximum.accumulate(pm[p])
        last[p] = np.maximum.accumulate(np.where(m, arr, -np.inf))
    active = np.isfinite(pm)
    if idle is not None:
        active &= (arr[None, :] - last) <= idle
        active[reg, idx] = True
    w = np.where(active, pm - L, np.inf).min(axis=0)
    w = np.where(np.isfinite(w), w, -np.inf)
    return np.maximum.accumulate(w)


def run_strategy(ev: Dict[str, np.ndarray], name: str) -> Dict[str, Any]:
    kind, L, idle, allowed = STRATEGIES[name]
    et, arr, val = ev["et"], ev["arr"], ev["value"]
    n, nw = len(et), DAY // W
    win = et // W
    end = (np.arange(nw) + 1) * W
    truth = np.bincount(win, weights=val, minlength=nw)
    if kind == "proc":
        pw = np.minimum((arr // W).astype(int), nw - 1)
        pub = np.bincount(pw, weights=val, minlength=nw)
        dropped = np.zeros(n, bool)
        return _score(ev, name, truth, pub, pub, dropped, np.zeros(nw), 0)
    if kind == "batch":
        cut = DAY + 3600
        dropped = arr > cut
        pub = np.bincount(win, weights=np.where(dropped, 0, val), minlength=nw)
        return _score(ev, name, truth, pub, pub, dropped, cut - end, 0)
    wm = watermark(ev, kind, L, idle)
    prev = np.concatenate([[-np.inf], wm[:-1]])
    dropped = prev >= (win + 1) * W + allowed
    j = np.searchsorted(wm, end, side="left")
    emit = arr[np.minimum(j, n - 1)]
    pos = np.arange(n)
    first_in = (~dropped) & (pos <= j[win])
    first = np.bincount(win, weights=np.where(first_in, val, 0), minlength=nw)
    final = np.bincount(win, weights=np.where(dropped, 0, val), minlength=nw)
    late_upd = (~dropped) & (pos > j[win])
    closed = j < n  # windows still open when the day's log ends are flushed, not timed
    return _score(ev, name, truth, first, final, dropped, (emit - end)[closed], int(late_upd.sum()))


def series(seed: int, names: Tuple[str, ...], lo: int = 17 * 12, hi: int = 20 * 12) -> Dict[str, list]:
    """Revenue per window as first published, against the truth, for windows lo..hi (default 17:00-20:00)."""
    ev = make_events(np.random.default_rng(seed))
    nw = DAY // W
    out = {"truth": np.bincount(ev["et"] // W, weights=ev["value"], minlength=nw)[lo:hi].tolist()}
    for nm in names:
        out[nm] = run_strategy(ev, nm)["first"][lo:hi]
    return out


def _score(ev: Dict[str, np.ndarray], name: str, truth: np.ndarray, first: np.ndarray, final: np.ndarray,
           dropped: np.ndarray, lat: np.ndarray, updates: int) -> Dict[str, Any]:
    val, under = ev["value"], ev["under"]
    peak = slice(STALL[0] // W, STALL[1] // W)
    return {
        "dropped": int(dropped.sum()),
        "dropped_value": int(val[dropped].sum()),
        "dropped_pct": round(100 * val[dropped].sum() / val.sum(), 2),
        "under_dropped_pct": round(100 * val[dropped & under].sum() / val[under].sum(), 1),
        "rest_dropped_pct": round(100 * val[dropped & ~under].sum() / val[~under].sum(), 2),
        "first_wrong": int((first != truth).sum()),
        "final_wrong": int((final != truth).sum()),
        "peak_short_pct": round(100 * (truth[peak] - first[peak]).sum() / truth[peak].sum(), 1),
        "worst_window_pct": round(float(100 * np.max(np.abs(first - truth) / np.maximum(truth, 1))), 1),
        "lat_p50": round(float(np.median(lat))),
        "lat_p99": round(float(np.percentile(lat, 99))),
        "lat_max": round(float(np.max(lat))),
        "updates": updates,
        "first": first.astype(np.int64).tolist(),
    }


def run(seed: int = 227, hazards: Tuple[str, ...] = HAZARDS) -> Dict[str, Any]:
    ev = make_events(np.random.default_rng(seed), tuple(hazards))
    return {"events": len(ev["et"]), "late_over_2min": int(((ev["arr"] - ev["et"]) > 120).sum()),
            "max_delay": round(float((ev["arr"] - ev["et"]).max())), "total_value": int(ev["value"].sum()),
            "strategies": {s: _slim(run_strategy(ev, s)) for s in STRATEGIES}}


def _slim(v: Dict[str, Any]) -> Dict[str, Any]:
    return {k: x for k, x in v.items() if k != "first"}


def delay_sweep(seed: int, delays: Tuple[int, ...]) -> Dict[int, Dict[str, Any]]:
    """Global watermark: the delay you pick buys completeness with latency."""
    ev = make_events(np.random.default_rng(seed))
    out = {}
    for L in delays:
        STRATEGIES["_sweep"] = ("global", L, None, 0)
        out[L] = _slim(run_strategy(ev, "_sweep"))
    del STRATEGIES["_sweep"]
    return out
