"""A day-by-day bill for one year of object storage: six fictional datasets under six lifecycle policies.

Rates are AWS's public price list for US East (N. Virginia). The datasets and their reads are fictional.
"""

from __future__ import annotations

import zlib
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

KB, MB = 1.0 / 1024**2, 1.0 / 1024  # in GB, binary, which is how S3 bills
MONTH = 365 / 12
YEAR, BACKLOG = 365, 365
RESTORE_DAYS = 7  # how long a restored copy is kept, billed at the Standard rate

# Price list published 2026-12-14. storage USD/GB-month, get and move USD/request, read USD/GB, min_days, floor_kb = smallest
# billed size, meta_kb = archive overhead billed at (this class, Standard), restore USD/request (None = opens instantly).
CLASSES: Dict[str, Dict[str, Any]] = {
    "Standard": dict(storage=0.023, get=0.4e-6, move=0.0, read=0.0, min_days=0, floor_kb=0, meta_kb=(0, 0), restore=None),
    "IA": dict(storage=0.0125, get=1e-6, move=10e-6, read=0.01, min_days=30, floor_kb=128, meta_kb=(0, 0), restore=None),
    "Glacier IR": dict(storage=0.004, get=10e-6, move=20e-6, read=0.03, min_days=90, floor_kb=128, meta_kb=(0, 0),
                       restore=None),
    "Glacier FR": dict(storage=0.0036, get=0.4e-6, move=30e-6, read=0.01, min_days=90, floor_kb=0, meta_kb=(32, 8),
                       restore=50e-6),
    "Deep Archive": dict(storage=0.00099, get=0.4e-6, move=50e-6, read=0.02, min_days=180, floor_kb=0, meta_kb=(32, 8),
                         restore=50e-6),
}
STD = CLASSES["Standard"]["storage"]
# Intelligent-Tiering: no retrieval fee, a fee per watched object, and a read moves the object back to the top tier.
INT = dict(tiers=((90, 0.004), (30, 0.0125), (0, 0.023)), get=0.4e-6, move=10e-6, watch=2.5e-6, min_kb=128)

Policy = List[Tuple[int, str]]
POLICIES: Dict[str, Policy] = {
    "leave in Standard": [],
    "IA at 30 days": [(30, "IA")],
    "textbook 30/90/180": [(30, "IA"), (90, "Glacier FR"), (180, "Deep Archive")],
    "Glacier IR at 30 days": [(30, "Glacier IR")],
    "Deep Archive at 30 days": [(30, "Deep Archive")],
    "Intelligent-Tiering": [(0, "INT")],
}


def _recent(age: np.ndarray, day: int) -> np.ndarray:
    return np.where(age < 7, 4.0, np.where(age < 30, 0.5, np.where(age < 90, 0.03, 0.002)))


def _training(age: np.ndarray, day: int) -> np.ndarray:
    return np.where((day % 14 == 3) & (age < 365), 1e9, 0.0)  # every two weeks, the whole last year. 1e9 = always


def _quarter(age: np.ndarray, day: int) -> np.ndarray:
    return np.where((day % 91 == 5) & ((age < 100) | ((age >= 365) & (age < 465))), 1e9, 0.0)  # this quarter, and last year's


# gb = written per day, size in GB, keep = days until deleted, part = share of bytes one read touches
DATASETS: Dict[str, Dict[str, Any]] = {
    "clickstream": dict(gb=20.0, size=128 * MB, keep=10**6, part=0.2, reads=_recent),
    "training set": dict(gb=15.0, size=64 * MB, keep=10**6, part=1.0, reads=_training),
    "quarter-end files": dict(gb=3.0, size=4 * MB, keep=10**6, part=1.0, reads=_quarter),
    "audit trail": dict(gb=5.0, size=8 * MB, keep=10**6, part=1.0, reads=lambda a, d: 0.0 * a),
    "nightly snapshots": dict(gb=100.0, size=256 * MB, keep=35, part=1.0, reads=lambda a, d: np.where(a < 5, 0.05, 0.001)),
    "app logs (20 KB)": dict(gb=2.0, size=20 * KB, keep=10**6, part=1.0, reads=lambda a, d: np.where(a < 14, 0.3, 0.0)),
}
FEES = ("storage", "padding", "moving", "reading", "early delete", "watching")


def billed(cls: str, size: float) -> Tuple[float, float]:
    """USD per month to keep one object: (its own bytes, the padding charged on top)."""
    c = CLASSES[cls]
    pad = max(0.0, c["floor_kb"] * KB - size) * c["storage"]
    return size * c["storage"], pad + c["meta_kb"][0] * KB * c["storage"] + c["meta_kb"][1] * KB * STD


def reads_for(ds: Dict[str, Any], rng: np.random.Generator, shock: Optional[int] = None, days: int = YEAR) -> np.ndarray:
    """reads[day, cohort]: how many times each daily partition is read. Drawn once, so every policy faces the same year."""
    born = np.arange(-BACKLOG, days)
    out = np.zeros((days, born.size), dtype=np.int64)
    for d in range(days):
        age = d - born
        lam = ds["reads"](age, d)
        n = np.where(lam >= 1e9, 1, rng.poisson(np.where(lam >= 1e9, 0.0, lam)))
        out[d] = np.where((age >= 0) & (age < ds["keep"]), n + (1 if d == shock else 0), 0)
    return out


def bill(ds: Dict[str, Any], policy: Policy, reads: np.ndarray, size_filter: bool = True) -> Dict[str, Any]:
    """One day at a time, from the morning the rule is switched on over a year of existing data, for len(reads) days.
    by_year splits the total; usd is the sum.
    size_filter: S3's default since September 2024, lifecycle skips objects under 128 KB."""
    born = np.arange(-BACKLOG, len(reads))
    by_year: List[float] = []
    size, n = ds["size"], ds["gb"] / ds["size"]
    names = list(CLASSES) + ["INT"]
    cls = np.zeros(born.size, dtype=int)
    since, seen, open_until = born.copy(), born.copy(), np.full(born.size, -1)
    usd = dict.fromkeys(FEES, 0.0)
    waits = 0
    rules = [] if size_filter and size < 128 * KB else sorted(policy)
    for d in range(len(reads)):
        age = d - born
        live = (age >= 0) & (age < ds["keep"])
        want = np.zeros(born.size, dtype=int)
        for at, to in rules:
            want[age >= at] = names.index(to)
        for k in np.unique(want[live & (want != cls)]):
            m = live & (want != cls) & (want == k)
            usd["early delete"] += _early(cls, since, m, d, size, n, names)
            rate = INT["move"] if names[k] == "INT" else CLASSES[names[k]]["move"]
            usd["moving"] += rate * n * int((m & ~((names[k] == "INT") & (born == d))).sum())  # born in INT: no move
            cls[m], since[m], seen[m] = k, d, d
        usd["early delete"] += _early(cls, since, (age == ds["keep"]), d, size, n, names)
        r = reads[d]
        for k, name in enumerate(names):
            m = live & (cls == k)
            if not m.any():
                continue
            hits = int(r[m].sum())
            if name == "INT":
                seen[m & (r > 0)] = d
                idle = d - seen
                rate = np.select([idle >= t for t, _ in INT["tiers"]], [p for _, p in INT["tiers"]])
                small = size < INT["min_kb"] * KB  # never watched, never moved down
                rate = np.full(born.size, STD) if small else rate
                usd["storage"] += float(rate[m].sum()) * ds["gb"] / MONTH
                usd["watching"] += 0.0 if small else int(m.sum()) * n * INT["watch"] / MONTH
                usd["reading"] += hits * n * INT["get"]
                continue
            c = CLASSES[name]
            own, pad = billed(name, size)
            usd["storage"] += own * n * int(m.sum()) / MONTH
            usd["padding"] += pad * n * int(m.sum()) / MONTH
            usd["reading"] += hits * n * c["get"]
            if c["restore"] is None:
                usd["reading"] += hits * ds["gb"] * ds["part"] * c["read"]
            else:  # the whole object is restored, then a Standard copy is kept for a week
                shut = m & (r > 0) & (open_until < d)
                waits += int(shut.sum())
                usd["reading"] += int(shut.sum()) * (n * c["restore"] + ds["gb"] * (c["read"] + STD * RESTORE_DAYS / MONTH))
                open_until[shut] = d + RESTORE_DAYS - 1
        if (d + 1) % YEAR == 0:
            by_year.append(sum(usd.values()) - sum(by_year))
    return {"usd": usd, "total": sum(usd.values()), "waits": waits, "by_year": by_year}


def _early(cls: np.ndarray, since: np.ndarray, m: np.ndarray, d: int, size: float, n: float, names: List[str]) -> float:
    """Leaving a class before its minimum stay bills the remaining days."""
    out = 0.0
    for k, name in enumerate(names[:-1]):
        left = np.maximum(0, CLASSES[name]["min_days"] - (d - since[m & (cls == k)]))
        out += float(left.sum()) / MONTH * sum(billed(name, size)) * n
    return out


def sticker(ds: Dict[str, Any], policy: Policy) -> float:
    """The slide version: bytes x storage rate by age, nothing else."""
    born = np.arange(-BACKLOG, YEAR)
    usd = 0.0
    for d in range(YEAR):
        age = d - born
        live = (age >= 0) & (age < ds["keep"])
        rate = np.full(born.size, STD)
        for at, to in sorted(policy):
            if to == "INT":
                for t, p in sorted(INT["tiers"]):
                    rate[age >= t] = p
            else:
                rate[age >= at] = CLASSES[to]["storage"]
        usd += float(rate[live].sum()) * ds["gb"] / MONTH
    return usd


def run(seed: int = 232, shock: Optional[int] = None, datasets: Optional[Dict[str, Any]] = None,
        size_filter: bool = True, days: int = YEAR) -> Dict[str, Dict[str, Any]]:
    out: Dict[str, Dict[str, Any]] = {}
    for name, ds in (datasets or DATASETS).items():
        rng = np.random.default_rng([seed, zlib.crc32(name.encode())])  # own stream: adding a dataset moves no other
        r = reads_for(ds, rng, shock, days)
        out[name] = {p: {**bill(ds, pol, r, size_filter), "sticker": sticker(ds, pol)} for p, pol in POLICIES.items()}
    return out


def payback_months(cls: str, size: float) -> Optional[float]:
    """Months in the class before the move from Standard is repaid, for an object nobody reads. None = never."""
    save = size * STD - sum(billed(cls, size))
    return CLASSES[cls]["move"] / save if save > 0 else None


def smallest_size_kb(cls: str, months: float = 12.0) -> float:
    """Smallest object, in KB, whose move is repaid within `months`."""
    lo, hi = 1 * KB, 1.0
    for _ in range(60):
        mid = (lo + hi) / 2
        p = payback_months(cls, mid)
        lo, hi = (lo, mid) if p is not None and p <= months else (mid, hi)
    return hi / KB


def reads_to_lose(cls: str, size: float = 128 * MB) -> float:
    """Full reads per month at which the class costs as much as Standard, ignoring the move. Restores never overlap."""
    c = CLASSES[cls]
    per = size * c["read"] + c["get"] - CLASSES["Standard"]["get"]
    if c["restore"] is not None:
        per += c["restore"] + size * STD * RESTORE_DAYS / MONTH
    return (size * STD - sum(billed(cls, size))) / per
