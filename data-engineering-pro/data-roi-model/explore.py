"""Prove the data team is worth it: value claims built as products of named assumptions, so a sceptical CFO can attack
the assumptions rather than the total.

Everything here is fictional. The register below is the whole model: every dollar of claimed value is a product of rows
in it, each row carries a point value, the CFO's plausible low and high, and the grade of evidence behind it.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

import numpy as np

TEAM_COST = 2_200_000.0  # USD a year: headcount plus platform, from finance (measured)

# key, initiative, label, point, low, high, evidence (measured / experiment / benchmark / opinion)
REGISTER: List[Dict[str, Any]] = [
    dict(key="margin", ini="(shared)", label="annual margin per retained customer, USD", point=420, low=400, high=440, ev="measured"),
    dict(key="churn_contacted", ini="churn model", label="at-risk customers contacted a year", point=60_000, low=57_000, high=62_000, ev="measured"),
    dict(key="churn_uplift", ini="churn model", label="save-rate uplift vs holdout", point=0.05, low=0.03, high=0.06, ev="experiment"),
    dict(key="churn_credit", ini="churn model", label="share of the save owed to the model, not the offer", point=0.8, low=0.3, high=0.9, ev="opinion"),
    dict(key="dash_managers", ini="retention dashboard", label="account managers using it", point=40, low=36, high=42, ev="measured"),
    dict(key="dash_saves", ini="retention dashboard", label="saves per manager a year because of it", point=30, low=10, high=35, ev="opinion"),
    dict(key="dash_credit", ini="retention dashboard", label="share owed to the dashboard", point=0.6, low=0.2, high=0.7, ev="opinion"),
    dict(key="crm_reach", ini="CRM segmentation", label="customers reached by segmented campaigns", point=200_000, low=190_000, high=205_000, ev="measured"),
    dict(key="crm_uplift", ini="CRM segmentation", label="retention uplift from segmenting", point=0.01, low=0.002, high=0.012, ev="benchmark"),
    dict(key="crm_credit", ini="CRM segmentation", label="share owed to the data team, not marketing", point=0.5, low=0.2, high=0.6, ev="opinion"),
    dict(key="fraud_flagged", ini="fraud rules", label="transactions flagged a year", point=9_000, low=8_800, high=9_200, ev="measured"),
    dict(key="fraud_precision", ini="fraud rules", label="share of flags confirmed as fraud", point=0.62, low=0.58, high=0.66, ev="measured"),
    dict(key="fraud_loss", ini="fraud rules", label="average loss per fraud, USD", point=310, low=290, high=330, ev="measured"),
    dict(key="fraud_counterfactual", ini="fraud rules", label="share the old process would NOT have caught", point=0.9, low=0.3, high=0.95, ev="opinion"),
    dict(key="inv_value", ini="inventory forecast", label="average inventory held, USD", point=30e6, low=29e6, high=31e6, ev="measured"),
    dict(key="inv_cut", ini="inventory forecast", label="inventory reduction from the forecast", point=0.04, low=0.01, high=0.05, ev="experiment"),
    dict(key="inv_carry", ini="inventory forecast", label="carrying cost per dollar held a year", point=0.22, low=0.15, high=0.25, ev="benchmark"),
    dict(key="bi_requests", ini="self-serve BI", label="analyst requests no longer raised a year", point=4_000, low=3_000, high=4_500, ev="measured"),
    dict(key="bi_hours", ini="self-serve BI", label="analyst hours per request", point=6, low=2, high=8, ev="opinion"),
    dict(key="bi_rate", ini="self-serve BI", label="loaded cost per analyst hour, USD", point=85, low=80, high=90, ev="measured"),
    dict(key="bi_cash", ini="self-serve BI", label="share of freed hours that becomes cash (a hire not made)", point=1.0, low=0.0, high=1.0, ev="opinion"),
    dict(key="dq_incidents", ini="data quality fixes", label="incidents avoided a year", point=18, low=4, high=20, ev="opinion"),
    dict(key="dq_cost", ini="data quality fixes", label="cost per incident, USD", point=45_000, low=10_000, high=60_000, ev="benchmark"),
    dict(key="price_revenue", ini="pricing dashboard", label="revenue on dashboard-priced products, USD", point=120e6, low=118e6, high=121e6, ev="measured"),
    dict(key="price_uplift", ini="pricing dashboard", label="price realisation uplift", point=0.004, low=0.0, high=0.005, ev="opinion"),
    dict(key="price_credit", ini="pricing dashboard", label="share owed to the dashboard, not the pricing team", point=0.5, low=0.1, high=0.6, ev="opinion"),
    dict(key="retention_pool", ini="(pool)", label="total retention margin gain this year, from finance", point=1.2e6, low=1.1e6, high=1.3e6, ev="measured"),
]

# initiative -> (outcome line, keys multiplied together)
INITIATIVES: Dict[str, Any] = {
    "churn model": ("retention", ["churn_contacted", "churn_uplift", "margin", "churn_credit"]),
    "retention dashboard": ("retention", ["dash_managers", "dash_saves", "margin", "dash_credit"]),
    "CRM segmentation": ("retention", ["crm_reach", "crm_uplift", "margin", "crm_credit"]),
    "fraud rules": ("fraud", ["fraud_flagged", "fraud_precision", "fraud_loss", "fraud_counterfactual"]),
    "inventory forecast": ("inventory", ["inv_value", "inv_cut", "inv_carry"]),
    "self-serve BI": ("productivity", ["bi_requests", "bi_hours", "bi_rate", "bi_cash"]),
    "data quality fixes": ("risk", ["dq_incidents", "dq_cost"]),
    "pricing dashboard": ("revenue", ["price_revenue", "price_uplift", "price_credit"]),
}
POOLS = {"retention": "retention_pool"}  # lines with a measured total that claims may not exceed
GRADES = ["measured", "experiment", "benchmark", "opinion"]


def points(register: Optional[List[Dict[str, Any]]] = None) -> Dict[str, float]:
    return {r["key"]: float(r["point"]) for r in (register or REGISTER)}


def value(v: Dict[str, Any], cap: bool = True) -> Dict[str, Any]:
    """Per-initiative value for one set of assumption values (scalars or numpy arrays of draws)."""
    raw = {n: np.prod([v[k] for k in keys], axis=0) for n, (_, keys) in INITIATIVES.items()}
    out = dict(raw)
    if cap:
        for line, pool_key in POOLS.items():
            names = [n for n, (ln, _) in INITIATIVES.items() if ln == line]
            claimed = sum(raw[n] for n in names)
            scale = np.minimum(1.0, v[pool_key] / np.maximum(claimed, 1e-9))
            for n in names:
                out[n] = raw[n] * scale
    return out


def total(v: Dict[str, Any], cap: bool = True) -> Any:
    return sum(value(v, cap).values())


def stance(name: str, register: Optional[List[Dict[str, Any]]] = None) -> Dict[str, float]:
    """point: the team's numbers. floor: opinion and benchmark rows at the CFO's low. hostile: every row at its low."""
    reg = register or REGISTER
    low_grades = {"point": set(), "floor": {"opinion", "benchmark"}, "hostile": set(GRADES)}[name]
    return {r["key"]: float(r["low"] if r["ev"] in low_grades else r["point"]) for r in reg}


def simulate(n: int = 20_000, seed: int = 234, register: Optional[List[Dict[str, Any]]] = None) -> np.ndarray:
    """Every assumption drawn triangular(low, point, high), independently; a shared key is drawn once per world."""
    rng = np.random.default_rng(seed)
    reg = register or REGISTER
    v = {}
    for r in reg:
        lo, mo, hi = float(r["low"]), float(r["point"]), float(r["high"])
        v[r["key"]] = np.full(n, mo) if hi == lo else rng.triangular(lo, mo, hi, n)
    return total(v)


def tornado(register: Optional[List[Dict[str, Any]]] = None) -> List[Dict[str, Any]]:
    """Each assumption alone at its low, everything else at point, overlap cap applied."""
    reg = register or REGISTER
    base = total(points(reg))
    out = []
    for r in reg:
        v = points(reg)
        v[r["key"]] = float(r["low"])
        out.append(dict(key=r["key"], ini=r["ini"], ev=r["ev"], drop=base - total(v)))
    return sorted(out, key=lambda d: -d["drop"])


def attack(register: Optional[List[Dict[str, Any]]] = None, cost: float = TEAM_COST) -> List[Dict[str, Any]]:
    """The CFO knocks assumptions to their low one at a time, always picking the one that hurts most next."""
    reg = register or REGISTER
    v = points(reg)
    steps = []
    left = [r for r in reg if r["low"] != r["point"]]
    while left:
        best = max(left, key=lambda r: total(v) - total({**v, r["key"]: float(r["low"])}))
        v[best["key"]] = float(best["low"])
        left.remove(best)
        steps.append(dict(key=best["key"], ev=best["ev"], roi=total(v) / cost))
    return steps


def opinion_share(register: Optional[List[Dict[str, Any]]] = None) -> float:
    """Share of the headline (uncapped) that rests on at least one opinion row."""
    reg = register or REGISTER
    ev = {r["key"]: r["ev"] for r in reg}
    raw = value(points(reg), cap=False)
    tot = sum(raw.values())
    return sum(raw[n] for n, (_, keys) in INITIATIVES.items() if any(ev[k] == "opinion" for k in keys)) / tot


def tri_inv(u: np.ndarray, lo: float, mo: float, hi: float) -> np.ndarray:
    """Inverse CDF of triangular(lo, mo, hi)."""
    if hi == lo:
        return np.full_like(u, mo)
    c = (mo - lo) / (hi - lo)
    return np.where(u < c, lo + np.sqrt(u * (hi - lo) * (mo - lo)), hi - np.sqrt((1 - u) * (hi - lo) * (hi - mo)))


def simulate_shared(n: int = 20_000, seed: int = 234, register: Optional[List[Dict[str, Any]]] = None) -> np.ndarray:
    """Same ranges, but every opinion row moves together: one optimist wrote them all, so they are wrong together."""
    rng = np.random.default_rng(seed)
    reg = register or REGISTER
    u_op = rng.random(n)
    v = {r["key"]: tri_inv(u_op if r["ev"] == "opinion" else rng.random(n), float(r["low"]), float(r["point"]),
                           float(r["high"])) for r in reg}
    return total(v)


def rescue(register: Optional[List[Dict[str, Any]]] = None, cost: float = TEAM_COST) -> List[Dict[str, Any]]:
    """Start at the evidence floor; restore the opinion/benchmark row that adds most, until the team breaks even.
    The rows it names are the ones worth measuring next."""
    reg = register or REGISTER
    v = stance("floor", reg)
    soft = [r for r in reg if r["ev"] in ("opinion", "benchmark") and r["low"] != r["point"]]
    steps = []
    while soft and total(v) < cost:
        best = max(soft, key=lambda r: total({**v, r["key"]: float(r["point"])}))
        v[best["key"]] = float(best["point"])
        soft.remove(best)
        steps.append(dict(key=best["key"], label=best["label"], ev=best["ev"], roi=total(v) / cost))
    return steps
