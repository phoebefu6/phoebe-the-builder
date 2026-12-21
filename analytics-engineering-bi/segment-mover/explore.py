"""Which segment moved the metric? Five automated segment scans against a fictional checkout with a planted answer.

A fictional shop: 6 countries x 3 devices x 5 channels x 2 visitor types = 180 atomic cells, ~300,000 visits a week.
Conversion is a product of per-dimension multipliers. Two weeks are simulated. Three worlds:

  planted  - one real change: Germany on Android converts 30% worse in week 2 (a broken payment button).
  mix      - no conversion rate changes anywhere; paid social's share of traffic rises from 18% to 30%.
  null     - nothing changes; week 2 is a fresh draw from week 1's rates.

The scan looks at every slice of depth 1 and 2 (16 + 91 = 107 slices), as segment-explorer products do. Five methods
name a culprit (top-1) and a flagged set. Every number in the README comes from evidence.py.
"""

from __future__ import annotations

import itertools
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
from scipy.stats import norm

SEED = 236
N_VISITS = 300_000
BASE_RATE = 0.03
DIMS: Dict[str, Dict[str, Tuple[float, float]]] = {  # value -> (traffic share, conversion multiplier)
    "country": {"US": (0.34, 1.10), "UK": (0.20, 1.00), "DE": (0.14, 0.95), "FR": (0.12, 0.90),
                "SG": (0.12, 1.05), "BR": (0.08, 0.70)},
    "device": {"ios": (0.35, 1.05), "android": (0.30, 0.85), "desktop": (0.35, 1.10)},
    "channel": {"search": (0.35, 1.10), "direct": (0.25, 1.30), "email": (0.12, 1.60), "paid_social": (0.18, 0.45),
                "affiliate": (0.10, 0.80)},
    "visitor": {"new": (0.60, 0.75), "returning": (0.40, 1.40)},
}
PLANT = {"country": "DE", "device": "android"}
PLANT_DROP = 0.30
MIX_SHARE = 0.30  # paid social's week-2 share in the mix world
ALPHA = 0.05
METHODS = ["pct_change", "raw_z", "bonferroni", "bh", "bh_contribution"]
NAMES = list(DIMS)
CELLS = list(itertools.product(*[list(DIMS[d]) for d in NAMES]))


def slices() -> List[Dict[str, str]]:
    """Every slice of depth 1 and 2: 16 + 91 = 107."""
    out: List[Dict[str, str]] = []
    for k in (1, 2):
        for dims in itertools.combinations(NAMES, k):
            for vals in itertools.product(*[list(DIMS[d]) for d in dims]):
                out.append(dict(zip(dims, vals)))
    return out


SLICES = slices()
MEMBER = np.array([[all(c[NAMES.index(d)] == v for d, v in s.items()) for c in CELLS] for s in SLICES])
PLANTED_CELLS = MEMBER[SLICES.index(PLANT)]
PLANTED_IDX = SLICES.index(PLANT)
PARENTS = [SLICES.index({d: v}) for d, v in PLANT.items()]


def label(s: Dict[str, str]) -> str:
    return " & ".join(f"{d}={v}" for d, v in s.items())


def cell_shares(mix: bool = False) -> np.ndarray:
    sh = np.array([np.prod([DIMS[d][v][0] for d, v in zip(NAMES, c)]) for c in CELLS])
    if mix:
        ps = np.array([c[2] == "paid_social" for c in CELLS])
        sh = np.where(ps, sh * MIX_SHARE / sh[ps].sum(), sh * (1 - MIX_SHARE) / sh[~ps].sum())
    return sh / sh.sum()


def cell_rates(plant: bool = False) -> np.ndarray:
    r = BASE_RATE * np.array([np.prod([DIMS[d][v][1] for d, v in zip(NAMES, c)]) for c in CELLS])
    return np.where(PLANTED_CELLS, r * (1 - PLANT_DROP), r) if plant else r


def draw(world: str, rng: np.random.Generator, n: int = N_VISITS) -> Tuple[np.ndarray, ...]:
    """Visits and conversions per cell for week 1 and week 2."""
    s0, r0 = cell_shares(), cell_rates()
    s1 = cell_shares(mix=world == "mix")
    r1 = cell_rates(plant=world == "planted")
    v0, v1 = rng.multinomial(n, s0), rng.multinomial(n, s1)
    return v0, rng.binomial(v0, r0), v1, rng.binomial(v1, r1)


def scan(v0: np.ndarray, c0: np.ndarray, v1: np.ndarray, c1: np.ndarray) -> Dict[str, np.ndarray]:
    """Per-slice rates, two-proportion z, and the slice's contribution to the change in the total rate."""
    V0, C0, V1, C1 = (MEMBER @ x for x in (v0, c0, v1, c1))
    r0, r1 = C0 / np.maximum(V0, 1), C1 / np.maximum(V1, 1)
    pooled = (C0 + C1) / np.maximum(V0 + V1, 1)
    se = np.sqrt(pooled * (1 - pooled) * (1 / np.maximum(V0, 1) + 1 / np.maximum(V1, 1)))
    z = np.where(se > 0, (r1 - r0) / np.where(se > 0, se, 1), 0.0)
    pct = np.where(r0 > 0, (r1 - r0) / np.where(r0 > 0, r0, 1), 0.0)
    w = (V0 / v0.sum() + V1 / v1.sum()) / 2
    return {"V0": V0, "r0": r0, "r1": r1, "z": z, "p": 2 * norm.sf(np.abs(z)), "pct": pct, "contrib": w * (r1 - r0),
            "share": V0 / v0.sum()}


def bh(p: np.ndarray, q: float = ALPHA) -> np.ndarray:
    order = np.argsort(p)
    m = len(p)
    ok = p[order] <= q * np.arange(1, m + 1) / m
    k = np.max(np.nonzero(ok)[0]) + 1 if ok.any() else 0
    out = np.zeros(m, bool)
    out[order[:k]] = True
    return out


def judge(s: Dict[str, np.ndarray]) -> Dict[str, Tuple[int, np.ndarray]]:
    """Each method's top-1 slice and flagged set."""
    m = len(SLICES)
    raw = s["p"] < ALPHA
    bon = s["p"] < ALPHA / m
    b = bh(s["p"])
    out = {
        "pct_change": (int(np.argmax(np.abs(s["pct"]))), np.abs(s["pct"]) >= 0.10),
        "raw_z": (int(np.argmax(np.abs(s["z"]))), raw),
        "bonferroni": (int(np.argmax(np.abs(s["z"]))), bon),
        "bh": (int(np.argmax(np.abs(s["z"]))), b),
    }
    contrib = np.where(b, np.abs(s["contrib"]), -1.0)
    out["bh_contribution"] = (int(np.argmax(contrib)) if b.any() else -1, b)
    return out


def decompose(v0: np.ndarray, c0: np.ndarray, v1: np.ndarray, c1: np.ndarray) -> Dict[str, float]:
    """Shift-share on the 180 atomic cells: total change = rate effect + mix effect, exactly (midpoint weights)."""
    w0, w1 = v0 / v0.sum(), v1 / v1.sum()
    r0, r1 = c0 / np.maximum(v0, 1), c1 / np.maximum(v1, 1)
    # an empty cell has no rate; borrow the other week's so it contributes only through mix
    r0 = np.where(v0 > 0, r0, r1)
    r1 = np.where(v1 > 0, r1, r0)
    rate = float(np.sum((w0 + w1) / 2 * (r1 - r0)))
    mix = float(np.sum((r0 + r1) / 2 * (w1 - w0)))
    return {"total": float(c1.sum() / v1.sum() - c0.sum() / v0.sum()), "rate": rate, "mix": mix}


def score(world: str, seeds: int = 300, seed: int = SEED) -> Dict[str, Dict[str, float]]:
    """Per method: exact top-1 hit, top-1 is a parent (DE or android), any false flag, mean false flags, mean flags."""
    rng = np.random.default_rng(seed)
    acc: Dict[str, Dict[str, List[float]]] = {k: {"hit": [], "parent": [], "any_false": [], "n_false": [], "n_flag": [],
                                                  "top_share": [], "named": []} for k in METHODS}
    disjoint = ~(MEMBER & PLANTED_CELLS).any(axis=1) if world == "planted" else np.ones(len(SLICES), bool)
    for _ in range(seeds):
        s = scan(*draw(world, rng))
        for k, (top, flags) in judge(s).items():
            a = acc[k]
            named = top >= 0 and bool(flags[top])
            a["named"].append(float(named))
            a["hit"].append(float(top == PLANTED_IDX and named))
            a["parent"].append(float(top in PARENTS and named))
            a["any_false"].append(float((flags & disjoint).any()))
            a["n_false"].append(float((flags & disjoint).sum()))
            a["n_flag"].append(float(flags.sum()))
            a["top_share"].append(float(s["share"][top]) if top >= 0 else np.nan)
    return {k: {m: float(np.nanmean(v)) if m != "top_share" else float(np.nanmedian(v)) for m, v in a.items()}
            for k, a in acc.items()}


def one_week(world: str, seed: int = SEED) -> Dict[str, Any]:
    """One concrete fortnight: what each method says, the top slices, and the shift-share split."""
    v0, c0, v1, c1 = draw(world, np.random.default_rng(seed))
    s = scan(v0, c0, v1, c1)
    j = judge(s)
    order = np.argsort(-np.abs(s["pct"]))[:5]
    return {"scan": s, "judge": j, "decomp": decompose(v0, c0, v1, c1),
            "top_pct": [(label(SLICES[i]), float(s["pct"][i]), float(s["share"][i]), float(s["p"][i])) for i in order],
            "named": {k: (label(SLICES[t]) if t >= 0 else "(nothing)") for k, (t, _) in j.items()}}


def verdict(v0: np.ndarray, c0: np.ndarray, v1: np.ndarray, c1: np.ndarray, method: str) -> Any:
    """One answer per method: a slice index, "mix" or None (nothing moved). mix_first is the recommended procedure:
    shift-share first; if the mix effect is larger than the rate effect the answer is the traffic mix, not a segment;
    otherwise the BH-flagged slice with the largest |z| (the most specific real move)."""
    s = scan(v0, c0, v1, c1)
    if method == "mix_first":
        flags = bh(s["p"])
        if not flags.any():
            return None
        d = decompose(v0, c0, v1, c1)
        if abs(d["mix"]) > abs(d["rate"]):
            return "mix"
        return int(np.argmax(np.where(flags, np.abs(s["z"]), -1.0)))
    top, flags = judge(s)[method]
    return top if top >= 0 and flags[top] else None


VERDICT_METHODS = METHODS + ["mix_first"]


def right_answer(world: str, v: Any) -> bool:
    return {"planted": v == PLANTED_IDX, "mix": v == "mix", "null": v is None}[world]


def correct(world: str, seeds: int = 300, seed: int = SEED, a: Optional[Dict[str, Any]] = None) -> Dict[str, float]:
    """Share of fortnights in which each method gives the right answer: the planted slice, "the mix", or nothing."""
    rng = np.random.default_rng(seed)
    hits = {k: 0 for k in VERDICT_METHODS}
    for _ in range(seeds):
        x = draw(world, rng)
        for k in VERDICT_METHODS:
            hits[k] += right_answer(world, verdict(*x, k))
    return {k: h / seeds for k, h in hits.items()}


def drop_sweep(drops: Tuple[float, ...] = (0.1, 0.2, 0.3, 0.4, 0.5), seeds: int = 200) -> Dict[float, Dict[str, float]]:
    global PLANT_DROP
    keep = PLANT_DROP
    out = {}
    try:
        for d in drops:
            PLANT_DROP = d
            out[d] = correct("planted", seeds=seeds)
    finally:
        PLANT_DROP = keep
    return out


def culprit(v0: np.ndarray, c0: np.ndarray, v1: np.ndarray, c1: np.ndarray) -> Dict[str, Any]:
    """The recommended answer for app.py, with the numbers behind it."""
    d = decompose(v0, c0, v1, c1)
    s = scan(v0, c0, v1, c1)
    v = verdict(v0, c0, v1, c1, "mix_first")
    out: Dict[str, Any] = {"decomp": d, "verdict": v, "flagged": int(bh(s["p"]).sum())}
    if isinstance(v, int):
        out.update(slice=label(SLICES[v]), pct=float(s["pct"][v]), share=float(s["share"][v]), p=float(s["p"][v]))
    return out
