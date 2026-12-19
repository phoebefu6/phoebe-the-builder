"""Write evidence.txt and results.json. Every number in the README comes from here. Seeded; the data team, its
initiatives and every assumption are fictional (see REGISTER in explore.py)."""

from __future__ import annotations

import json
import platform
from typing import Any, List

import explore as E
import numpy as np

C = E.TEAM_COST


def m(x: float) -> str:
    return f"${x / 1e6:,.2f}M"


def section_headline() -> List[str]:
    raw, cap = E.value(E.points(), cap=False), E.value(E.points())
    out = [f"{'initiative':22s} {'claimed':>10s} {'after cap':>10s}"]
    for n in raw:
        out.append(f"{n:22s} {m(raw[n]):>10s} {m(cap[n]):>10s}")
    rt, ct = sum(raw.values()), sum(cap.values())
    ret = sum(raw[n] for n, (ln, _) in E.INITIATIVES.items() if ln == "retention")
    out.append(f"{'all eight':22s} {m(rt):>10s} {m(ct):>10s}")
    out.append(f"team cost {m(C)}: headline ROI {rt / C:.2f}x, after the overlap cap {ct / C:.2f}x")
    out.append(f"retention: three initiatives claim {m(ret)} of a {m(E.points()['retention_pool'])} measured gain "
               f"({ret / E.points()['retention_pool']:.0%})")
    out.append(f"share of the headline resting on at least one opinion row: {E.opinion_share():.0%}")
    return out


def section_stances() -> List[str]:
    out = []
    for s, desc in (("point", "the team's numbers"), ("floor", "opinion and benchmark rows at the CFO's low"),
                    ("hostile", "every row at its low")):
        t = E.total(E.stance(s))
        out.append(f"{s:8s} {m(t):>8s}  ROI {t / C:.2f}x  ({desc})")
    return out


def section_sim(seed: int = 234) -> List[str]:
    d, e = E.simulate(seed=seed), E.simulate_shared(seed=seed)
    out = []
    for name, x in (("independent rows", d), ("opinion rows move together", e)):
        p10, p50 = np.percentile(x, [10, 50])
        out.append(f"{name:27s} P10 {p10 / C:.2f}x  median {p50 / C:.2f}x  P(ROI < 1) {(x < C).mean():.1%}")
    out.append(f"the team's own point values sit above the median of their own ranges: point "
               f"{E.total(E.points()) / C:.2f}x vs median {np.median(d) / C:.2f}x")
    return out


def section_tornado() -> List[str]:
    t = E.tornado()
    out = [f"{'assumption at its low':22s} {'grade':10s} {'value lost':>10s}"]
    for d in t[:8]:
        out.append(f"{d['key']:22s} {d['ev']:10s} {m(d['drop']):>10s}")
    ret = [d for d in t if d["ini"] in ("churn model", "retention dashboard", "CRM segmentation")]
    zero = [d for d in ret if d["drop"] == 0]
    out.append(f"retention rows that move the total by $0 at their low (the cap absorbs them): {len(zero)} of {len(ret)}")
    return out


def section_attack() -> List[str]:
    steps = E.attack()
    k = next(i for i, s in enumerate(steps) if s["roi"] < 1)
    out = [f"{i + 1}. {s['key']:22s} {s['ev']:10s} ROI {s['roi']:.2f}x" for i, s in enumerate(steps[: k + 1])]
    out.append(f"the case falls below 1x after {k + 1} assumptions, all of them opinion")
    out.append("from the evidence floor, restoring one row breaks even: " +
               ", ".join(f"{r['key']} ({r['roi']:.2f}x)" for r in E.rescue()))
    return out


def section_seeds() -> List[str]:
    out = []
    for s in range(1, 11):
        d, e = E.simulate(seed=s), E.simulate_shared(seed=s)
        out.append(f"seed {s:2d}  independent P10 {np.percentile(d, 10) / C:.2f}x P<1 {(d < C).mean():.2%}  "
                   f"together P10 {np.percentile(e, 10) / C:.2f}x P<1 {(e < C).mean():.1%}")
    return out


def build() -> Any:
    secs = [("Claims, with the overlap cap", section_headline()), ("Three stances", section_stances()),
            ("Monte Carlo, 20,000 worlds, seed 234", section_sim()), ("Tornado: one row at its low", section_tornado()),
            ("The CFO's attack, worst row first", section_attack()), ("Ten seeds", section_seeds())]
    txt = "data-roi-model evidence (fictional team, Generator seed 234)\n"
    for i, (title, lines) in enumerate(secs, 1):
        txt += f"\n{i}. {title}\n" + "\n".join(lines) + "\n"
    payload = {
        "raw": E.value(E.points(), cap=False), "capped": E.value(E.points()),
        "stances": {s: E.total(E.stance(s)) for s in ("point", "floor", "hostile")},
        "tornado": E.tornado(), "attack": E.attack(), "rescue": E.rescue(), "cost": C,
        "opinion_share": E.opinion_share(),
        "sim": {"independent": E.simulate().tolist()[:4000], "together": E.simulate_shared().tolist()[:4000]},
    }
    return txt, payload


if __name__ == "__main__":
    txt, payload = build()
    txt += f"\npython {platform.python_version()}, numpy {np.__version__}\n"
    open("evidence.txt", "w").write(txt)
    json.dump(payload, open("results.json", "w"), indent=1, default=float)
    print(txt)
