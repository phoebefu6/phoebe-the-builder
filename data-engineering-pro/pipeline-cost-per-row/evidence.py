"""Write evidence.txt and results.json. Every number in the README comes from here. Seeded; the pipelines are fictional
and the money is a model (see ASSUMPTIONS in explore.py)."""

from __future__ import annotations

import json
import platform
from typing import Any, Dict, List

import explore as E

FULL, INCR, FX, LEDGER = "orders (full rebuild)", "orders (incremental)", "fx rates", "finance ledger"
SHARED = {"auto_suspend_s": 0.0, "min_billed_s": 0.0}


def fmt(v: float) -> str:
    return "no reader" if v == float("inf") else f"{v:,.4f}" if v < 1 else f"{v:,.2f}"


def section_pipelines(s: Dict[str, Any]) -> List[str]:
    out = [f"{'pipeline':24s} {'30-day cost':>12s} {'saved by fix':>13s}  fix"]
    for n, r in s["rows"].items():
        out.append(f"{n:24s} {r['m']['total cost']:12,.2f} {r['saved']:13,.2f}  {r['fix']}")
    tot = sum(r["m"]["total cost"] for r in s["rows"].values())
    sav = sum(r["saved"] for r in s["rows"].values())
    out.append(f"{'all eight':24s} {tot:12,.2f} {sav:13,.2f}  {sav / tot:.0%} of the bill is avoidable")
    return out


def section_metrics(s: Dict[str, Any]) -> List[str]:
    out = [f"{'metric':22s} {'rank agreement':>15s} {'names as dearest':>24s} {'its top 3 hold':>15s}"]
    for k, v in s["score"].items():
        out.append(f"{k:22s} {v['rho']:15.2f} {v['names']:>24s} {v['top3_share']:14.0%}")
    out.append(f"{'(money saved by fix)':22s} {1.0:15.2f} {s['true_top']:>24s} {'':>15s}")
    return out


def section_same_table(s: Dict[str, Any]) -> List[str]:
    f, i = s["rows"][FULL]["m"], s["rows"][INCR]["m"]
    led = s["rows"][LEDGER]["m"]
    per_loaded = sorted(s["rows"], key=lambda n: s["rows"][n]["m"]["cost per row loaded"])
    return [
        f"cost per million rows loaded: full rebuild {fmt(f['cost per row loaded'])}, incremental {fmt(i['cost per row loaded'])}"
        f" ({i['cost per row loaded'] / f['cost per row loaded']:,.0f}x dearer per row)",
        f"30-day cost: full rebuild {f['total cost']:,.2f}, incremental {i['total cost']:,.2f}"
        f" ({f['total cost'] / i['total cost']:.1f}x dearer in money)",
        f"cheapest per row loaded, of eight: {per_loaded[0]} (rank 1), {per_loaded[1]} (rank 2)",
        f"cost per million new rows: orders full rebuild {fmt(f['cost per new row'])} (fixable),"
        f" finance ledger {fmt(led['cost per new row'])} (must stay full)",
    ]


def section_warehouse(s: Dict[str, Any], sh: Dict[str, Any]) -> List[str]:
    own, shared = s["rows"][FX]["m"]["total cost"], sh["rows"][FX]["m"]["total cost"]
    tot_own = sum(r["m"]["total cost"] for r in s["rows"].values())
    tot_sh = sum(r["m"]["total cost"] for r in sh["rows"].values())
    order_own = sorted(s["rows"], key=lambda n: -s["rows"][n]["saved"])[:3]
    order_sh = sorted(sh["rows"], key=lambda n: -sh["rows"][n]["saved"])[:3]
    return [
        f"fx rates (300 rows a day, 288 runs): own warehouse {own:,.2f}, on a warehouse already running {shared:,.2f}"
        f" ({1 - shared / own:.0%} of its bill is minimum billing and idle tail)",
        f"clickstream (6,000,000 rows a day) on its own warehouse: {s['rows']['clickstream']['m']['total cost']:,.2f}",
        f"whole estate: {tot_own:,.2f} on own warehouses, {tot_sh:,.2f} as marginal work ({1 - tot_sh / tot_own:.0%} idle)",
        f"biggest savings, own warehouses: {', '.join(order_own)}",
        f"biggest savings, shared warehouse: {', '.join(order_sh)}",
    ]


def week(sim: Dict[str, Any], start: int) -> float:
    """Cost per million new rows over seven days, so one noisy day cannot make the trend."""
    sl = slice(start, start + 7 if start + 7 != 0 else None)
    return float(sim["usd"][sl].sum() / sim["new"][sl].sum() * 1e6)


def section_growth(s: Dict[str, Any]) -> List[str]:
    out = []
    for n in (FULL, INCR):
        sim = s["rows"][n]["sim"]
        d1, d180 = week(sim, 0), week(sim, -7)
        out.append(f"{n:24s} cost per million new rows: first week {d1:,.2f}, last week {d180:,.2f} ({d180 / d1:.1f}x)")
    return out


def section_seeds(n: int = 10) -> Dict[str, Any]:
    tops, rho = set(), {k: [] for k in E.METRICS}
    for sd in range(1, n + 1):
        t = E.study(sd)
        tops.add(t["true_top"])
        for k in E.METRICS:
            rho[k].append(t["score"][k]["rho"])
    return {"n": n, "tops": sorted(tops), "rho": {k: (min(v), max(v)) for k, v in rho.items()}}


def build() -> tuple:
    s = E.study()
    sh = E.study(a={**E.ASSUMPTIONS, **SHARED})
    sd = section_seeds()
    lines = [f"pipeline-cost-per-row evidence | Generator(233) | python {platform.python_version()} | money is modelled", ""]
    for i, (title, body) in enumerate([
        ("Eight pipelines, last 30 of 180 days, each on its own smallest warehouse", section_pipelines(s)),
        ("Six unit metrics scored against the money each pipeline's fix saves (rank agreement = Spearman)",
         section_metrics(s)),
        ("One table, two pipelines", section_same_table(s)),
        ("The warehouse minimum", section_warehouse(s, sh)),
        ("A full rebuild gets dearer every day", section_growth(s)),
        (f"Seeds 1-{sd['n']}", [f"money-saved leader in every seed: {', '.join(sd['tops'])}"]
         + [f"{k:22s} rank agreement {lo:.2f} to {hi:.2f}" for k, (lo, hi) in sd["rho"].items()]),
    ], start=1):
        lines += [f"{i}. {title}"] + body + [""]
    txt = "\n".join(lines).rstrip() + "\n"
    strip = lambda st: {n: {"m": r["m"], "fix": r["fix"], "saved": r["saved"]} for n, r in st["rows"].items()}  # noqa: E731
    payload = {"rows": strip(s), "score": s["score"], "true_top": s["true_top"], "shared": strip(sh),
               "shared_top": sh["true_top"], "seeds": sd,
               "growth": {n: [week(s["rows"][n]["sim"], 0), week(s["rows"][n]["sim"], -7)] for n in (FULL, INCR)},
               "daily": {n: [float(x) for x in s["rows"][n]["sim"]["usd"]] for n in s["rows"]}}
    return txt, payload


if __name__ == "__main__":
    txt, payload = build()
    open("evidence.txt", "w").write(txt)
    json.dump(json.loads(json.dumps(payload).replace("Infinity", '"inf"')), open("results.json", "w"), indent=1)
    print(txt)
