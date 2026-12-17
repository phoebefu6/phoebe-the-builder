"""Write evidence.txt and results.json. Every number in the README comes from here. Seeded; the datasets are fictional,
the rates are AWS's public price list."""

from __future__ import annotations

import json
import platform
from typing import Any, Dict, List, Tuple

import explore as E

BASE, TEXT = "leave in Standard", "textbook 30/90/180"
LOGS = "app logs (20 KB)"


def lake(r: Dict[str, Any], p: str, key: str = "total") -> float:
    return sum(r[n][p][key] for n in r)


def best(r: Dict[str, Any], instant: bool) -> Dict[str, str]:
    """Cheapest policy per dataset on the real bill. instant: only policies where no read had to wait for a restore."""
    return {n: min((p for p in r[n] if not instant or r[n][p]["waits"] == 0), key=lambda p: r[n][p]["total"]) for n in r}


def packed_logs() -> Dict[str, Any]:
    """The same log bytes written as 128 MB objects. Packing costs one GET per small object; compute is left out."""
    ds = {**E.DATASETS[LOGS], "size": 128 * E.MB}
    v = E.run(datasets={LOGS: ds})[LOGS]
    gets = E.DATASETS[LOGS]["gb"] / E.DATASETS[LOGS]["size"] * (E.BACKLOG + E.YEAR) * E.CLASSES["Standard"]["get"]
    return {"gets_usd": gets, "usd": {p: x["total"] + gets for p, x in v.items()}}


def seeds(n: int = 10) -> Dict[str, Any]:
    any_, inst, cut = set(), set(), []
    for s in range(1, n + 1):
        r = E.run(s)
        any_.add(json.dumps(best(r, False)))
        inst.add(json.dumps(best(r, True)))
        cut.append(1 - lake(r, TEXT) / lake(r, BASE))
    return {"n": n, "winners": len(any_), "winners_instant": len(inst), "cut_min": min(cut), "cut_max": max(cut)}


def build(n_seeds: int = 10) -> Tuple[str, Dict[str, Any]]:
    r = E.run()
    L: List[str] = ["storage-tiering evidence (seed 232, fictional datasets, AWS us-east-1 list prices of 2026-12-14)", ""]
    L.append("1. The whole lake, one year: what the storage rates promise and what the bill says (USD)")
    L.append(f"{'policy':26s}{'promised':>10s}{'cut':>6s}{'billed':>9s}{'cut':>6s}{'reads that waited':>19s}")
    for p in E.POLICIES:
        s, t = lake(r, p, "sticker"), lake(r, p)
        L.append(f"{p:26s}{s:10,.0f}{1 - s / lake(r, BASE, 'sticker'):6.0%}{t:9,.0f}{1 - t / lake(r, BASE):6.0%}"
                 f"{lake(r, p, 'waits'):19,.0f}")
    L.append("")
    L.append("2. Dataset by dataset, billed (USD). * = cheapest, ! = some reads waited for a restore")
    L.append(f"{'':26s}" + "".join(f"{n.split(' (')[0]:>19s}" for n in r))
    b_any, b_inst = best(r, False), best(r, True)
    for p in E.POLICIES:
        L.append(f"{p:26s}" + "".join(
            f"{format(r[n][p]['total'], ',.0f') + ('*' if b_any[n] == p else '') + ('!' if r[n][p]['waits'] else ''):>19s}"
            for n in r))
    mix = {k: sum(r[n][b[n]]["total"] for n in r) for k, b in (("any", b_any), ("instant", b_inst))}
    L.append(f"best policy per dataset: {mix['any']:,.0f}; using only those where no read waited: {mix['instant']:,.0f}")
    L.append("")
    L.append(f"3. Where the {TEXT} money went (USD)")
    L.append(f"{'':20s}" + "".join(f"{f:>14s}" for f in E.FEES))
    for n in r:
        L.append(f"{n:20s}" + "".join(f"{r[n][TEXT]['usd'][f]:14,.0f}" for f in E.FEES))
    L.append("")
    L.append("4. Small objects: 20 KB logs, with S3's 128 KB size filter, without it, and packed into 128 MB objects (USD)")
    off = E.run(datasets={LOGS: E.DATASETS[LOGS]}, size_filter=False)[LOGS]
    pack = packed_logs()
    for p in E.POLICIES:
        L.append(f"{p:26s}{r[LOGS][p]['total']:9,.0f}{off[p]['total']:9,.0f}{pack['usd'][p]:9,.0f}")
    L.append("")
    L.append("5. Break-even lines, straight from the rates")
    L.append(f"{'class':14s}{'20 KB repaid in':>18s}{'smallest size repaid in 12 months':>36s}{'full reads a month that undo it':>34s}")
    be = {}
    for c in list(E.CLASSES)[1:]:
        m = E.payback_months(c, 20 * E.KB)
        be[c] = {"months_20kb": m, "min_kb": E.smallest_size_kb(c), "reads": E.reads_to_lose(c)}
        L.append(f"{c:14s}{'never' if m is None else f'{m / 12:.1f} years':>18s}{be[c]['min_kb']:33.0f} KB{be[c]['reads']:34.2f}")
    L.append("")
    L.append("6. One surprise: a single backfill reads every live partition once, on day 200 (USD)")
    sh = E.run(shock=200)
    shock = {}
    for p in list(E.POLICIES):
        extra = (lake(sh, p) - lake(r, p)) - (lake(sh, BASE) - lake(r, BASE))
        saved = lake(r, BASE) - lake(r, p)
        shock[p] = {"extra": extra, "saved": saved}
        if p != BASE:
            L.append(f"{p:26s} adds {extra:5,.0f} against a year's saving of {saved:6,.0f} ({extra / saved:.0%})")
    L.append("")
    L.append("7. Year two, after the one-off move of old data is paid, and other seeds")
    two = E.run(days=2 * E.YEAR)
    years = {p: [sum(two[n][p]["by_year"][y] for n in two) for y in (0, 1)] for p in E.POLICIES}
    for p, (y1, y2) in years.items():
        L.append(f"{p:26s} year one {1 - y1 / years[BASE][0]:4.0%} off, year two {1 - y2 / years[BASE][1]:4.0%} off")
    worse = {n: [p for p in E.POLICIES if p != BASE and two[n][p]["by_year"][1] > two[n][BASE]["by_year"][1] + 0.5] for n in two}
    for n, ps in worse.items():
        if ps:
            L.append(f"still dearer than Standard in year two, {n}: {', '.join(ps)}")
    sd = seeds(n_seeds)
    L.append(f"{sd['n']} seeds: {sd['winners']} distinct set of winners, {sd['winners_instant']} without waiting; "
             f"{TEXT} cut {sd['cut_min']:.1%} to {sd['cut_max']:.1%}")
    L.append("")
    L.append(f"python {platform.python_version()}")
    return "\n".join(L) + "\n", {"r": r, "best": b_any, "best_instant": b_inst, "mix": mix, "unfiltered": off, "packed": pack,
                                 "break_even": be, "shock": shock, "years": years, "worse_year_two": worse, "seeds": sd}


if __name__ == "__main__":
    txt, payload = build()
    open("evidence.txt", "w").write(txt)
    json.dump(payload, open("results.json", "w"), indent=1)
    print(txt)
