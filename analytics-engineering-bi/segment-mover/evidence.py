"""Write evidence.txt and results.json. Every number in the README comes from here. Seeded; the shop, its traffic and
its conversion rates are fictional (see explore.py)."""

from __future__ import annotations

import json
import platform
from typing import Any, Dict, List

import explore as E
import numpy as np

WORLDS = ["planted", "mix", "null"]


def section_one_fortnight() -> List[str]:
    out = []
    for w in WORLDS:
        o = E.one_week(w)
        d = o["decomp"]
        out.append(f"{w:8s} total {d['total'] * 100:+.3f} pp = rate {d['rate'] * 100:+.3f} pp + mix {d['mix'] * 100:+.3f} pp")
        for k, name in o["named"].items():
            out.append(f"  {k:16s} names {name}")
    return out


def section_correct(c: Dict[str, Dict[str, float]]) -> List[str]:
    out = [f"{'method':16s} " + " ".join(f"{w:>8s}" for w in WORLDS) + f" {'worst':>8s}"]
    for k in E.VERDICT_METHODS:
        row = [c[w][k] for w in WORLDS]
        out.append(f"{k:16s} " + " ".join(f"{x:8.1%}" for x in row) + f" {min(row):8.1%}")
    out.append("right answer: planted = country=DE & device=android; mix = 'the traffic mix'; null = nothing")
    return out


def section_flags(s: Dict[str, Dict[str, Dict[str, float]]]) -> List[str]:
    out = [f"{'method':16s} {'null: flags':>11s} {'any':>6s} {'mix: flags':>11s} {'planted: false':>14s}"]
    for k in E.METHODS:
        n, m, p = s["null"][k], s["mix"][k], s["planted"][k]
        out.append(f"{k:16s} {n['n_flag']:11.2f} {n['any_false']:6.1%} {m['n_flag']:11.2f} {p['n_false']:14.2f}")
    out.append(f"{len(E.SLICES)} slices scanned; 'planted: false' counts flagged slices containing no Android user in Germany")
    return out


def section_small(s: Dict[str, Dict[str, Dict[str, float]]], paid: float) -> List[str]:
    planted_share = float(E.cell_shares()[E.PLANTED_CELLS].sum())
    out = [f"planted slice traffic share {planted_share:.1%}"]
    for w in WORLDS:
        out.append(f"{w:8s} median share of the top slice: pct_change {s[w]['pct_change']['top_share']:.1%}, "
                   f"largest |z| {s[w]['raw_z']['top_share']:.1%}")
    out.append(f"mix world: channel=paid_social, the only thing that changed, is BH-flagged in {paid:.1%} of fortnights")
    return out


def section_parents(rng_seed: int = E.SEED, seeds: int = 300) -> List[str]:
    rng = np.random.default_rng(rng_seed)
    tally = {k: {"planted": 0, "parent": 0, "other": 0, "nothing": 0} for k in ("bh", "bh_contribution", "mix_first")}
    for _ in range(seeds):
        x = E.draw("planted", rng)
        for k in tally:
            v = E.verdict(*x, k)
            key = ("nothing" if v is None else "other" if v == "mix" else "planted" if v == E.PLANTED_IDX
                   else "parent" if v in E.PARENTS else "other")
            tally[k][key] += 1
    out = [f"{'method':16s} {'DE&android':>10s} {'DE or android':>13s} {'other/mix':>9s} {'nothing':>8s}"]
    for k, t in tally.items():
        out.append(f"{k:16s} {t['planted'] / seeds:10.1%} {t['parent'] / seeds:13.1%} {t['other'] / seeds:9.1%} "
                   f"{t['nothing'] / seeds:8.1%}")
    return out


def section_sweep(sw: Dict[float, Dict[str, float]]) -> List[str]:
    keys = ["pct_change", "raw_z", "bh", "bh_contribution", "mix_first"]
    out = [f"{'drop':>5s} " + " ".join(f"{k:>15s}" for k in keys)]
    for d, r in sw.items():
        out.append(f"{d:5.0%} " + " ".join(f"{r[k]:15.1%}" for k in keys))
    return out


def section_seeds() -> List[str]:
    out = []
    for s in range(1, 6):
        r = {w: E.correct(w, seeds=100, seed=s) for w in WORLDS}
        out.append(f"seed {s}: mix_first planted {r['planted']['mix_first']:.0%} mix {r['mix']['mix_first']:.0%} "
                   f"null {r['null']['mix_first']:.0%} | bh planted {r['planted']['bh']:.0%} mix {r['mix']['bh']:.0%} "
                   f"null {r['null']['bh']:.0%}")
    return out


def paid_social_flag_rate(seeds: int = 300) -> float:
    rng = np.random.default_rng(E.SEED)
    i = E.SLICES.index({"channel": "paid_social"})
    return float(np.mean([E.bh(E.scan(*E.draw("mix", rng))["p"])[i] for _ in range(seeds)]))


def build() -> Any:
    c = {w: E.correct(w) for w in WORLDS}
    s = {w: E.score(w) for w in WORLDS}
    sw = E.drop_sweep()
    paid = paid_social_flag_rate()
    sections = [
        ("One fortnight in each world", section_one_fortnight()),
        ("Right answer, 300 fortnights per world", section_correct(c)),
        ("Flags raised", section_flags(s)),
        ("Small slices and the real cause", section_small(s, paid)),
        ("Where the top slice lands, planted world", section_parents()),
        ("Size of the break vs right answer, planted world", section_sweep(sw)),
        ("Other seeds", section_seeds()),
    ]
    head = (f"segment-mover evidence, seed {E.SEED}, {E.N_VISITS:,} visits a week, {len(E.SLICES)} slices, "
            f"python {platform.python_version()}")
    txt = head + "\n\n" + "\n\n".join(f"{i}. {title}\n" + "\n".join(lines) for i, (title, lines) in
                                       enumerate(sections, 1)) + "\n"
    payload = {"correct": c, "score": s, "sweep": {str(k): v for k, v in sw.items()}, "paid_social_flagged": paid,
               "decomp": {w: E.one_week(w)["decomp"] for w in WORLDS}}
    return txt, payload


if __name__ == "__main__":
    txt, payload = build()
    open("evidence.txt", "w").write(txt)
    json.dump(payload, open("results.json", "w"), indent=1)
    print(txt)
