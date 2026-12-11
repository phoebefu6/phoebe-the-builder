"""Write evidence.txt and results.json. Every number in the README comes from here. Seeded, fictional."""

from __future__ import annotations

import json
import platform
from typing import Any, Dict, List

import explore as E
import numpy as np

VARIANTS = {"clean": (), "offline couriers": ("offline couriers",), "producer stall": ("producer stall",),
            "idle partition": ("idle partition",), "all three": tuple(E.HAZARDS)}
DELAYS = (0, 10, 60, 120, 300, 600, 1800, 3600, 7200)


def study() -> Dict[str, Any]:
    return {"variants": {k: E.run(227, hz) for k, hz in VARIANTS.items()},
            "sweep": {str(k): v for k, v in E.delay_sweep(227, DELAYS).items()}}


def seeds(n: int = 30) -> Dict[str, Dict[str, List[float]]]:
    keys = ("dropped_pct", "under_dropped_pct", "final_wrong", "first_wrong", "lat_p99")
    out: Dict[str, Dict[str, List[float]]] = {s: {k: [] for k in keys} for s in E.STRATEGIES}
    for s in range(1, n + 1):
        r = E.run(s)
        for name, v in r["strategies"].items():
            for k in keys:
                out[name][k].append(v[k])
    return out


def hm(sec: float) -> str:
    sec = int(sec)
    return f"{sec // 3600}h{sec % 3600 // 60:02d}m" if sec >= 3600 else (f"{sec // 60}m{sec % 60:02d}s" if sec >= 60
                                                                          else f"{sec}s")


def lines(r: Dict[str, Any], s: Dict[str, Dict[str, List[float]]]) -> List[str]:
    v = r["variants"]
    a = v["all three"]
    out = [f"watermark-lateness evidence: one fictional day of courier events (Generator(227), {a['events']:,} events "
           f"with all three hazards), 288 five-minute event-time windows, {len(E.STRATEGIES)} strategies, numpy "
           f"{np.__version__} (Python {platform.python_version()}), each hazard alone, a delay sweep and 30 seeds.", ""]

    out.append("1. Each hazard alone: events dropped / windows whose first published revenue is wrong / p99 wait "
               "after the window ends")
    out.append(f"   {'strategy':<40}" + "".join(f"{k:>22}" for k in VARIANTS))
    for name in E.STRATEGIES:
        cells = [f"{v[k]['strategies'][name]['dropped']}/{v[k]['strategies'][name]['first_wrong']}/"
                 f"{hm(v[k]['strategies'][name]['lat_p99'])}" for k in VARIANTS]
        out.append(f"   {name:<40}" + "".join(f"{c:>22}" for c in cells))
    out.append("   late beyond 2 min: " + "; ".join(f"{k} {v[k]['late_over_2min']:,}" for k in VARIANTS))
    out.append("")

    out.append(f"2. All three hazards: {a['events']:,} events, {a['late_over_2min']:,} arrive more than 2 min late "
               f"(longest {hm(a['max_delay'])}), revenue {a['total_value']:,} cents")
    out.append(f"   {'strategy':<40}{'dropped':>8}{'revenue lost':>13}{'first wrong':>12}{'final wrong':>12}"
               f"{'18:00-18:25 short':>18}{'wait p50':>10}{'p99':>9}{'max':>9}{'corrections':>12}")
    for name, x in a["strategies"].items():
        out.append(f"   {name:<40}{x['dropped']:>8,}{x['dropped_pct']:>12}%{x['first_wrong']:>12}{x['final_wrong']:>12}"
                   f"{x['peak_short_pct']:>17}%{hm(x['lat_p50']):>10}{hm(x['lat_p99']):>9}{hm(x['lat_max']):>9}"
                   f"{x['updates']:>12,}")
    out.append("")

    out.append("3. Who loses the dropped revenue (all three hazards): share of each group's revenue dropped")
    for name, x in a["strategies"].items():
        out.append(f"   {name:<40} underground couriers {x['under_dropped_pct']:>5}%   everyone else "
                   f"{x['rest_dropped_pct']:>5}%")
    out.append("")

    out.append("4. Global watermark delay sweep (all three hazards): completeness bought with waiting")
    for L, x in r["sweep"].items():
        out.append(f"   delay {hm(int(L)):>7}: revenue lost {x['dropped_pct']:>5}% (underground {x['under_dropped_pct']:>5}%), "
                   f"18:00-18:25 short {x['peak_short_pct']:>5}%, windows wrong {x['final_wrong']:>3}, wait p50 "
                   f"{hm(x['lat_p50']):>7}")
    out.append("")

    out.append(f"5. Over {len(next(iter(s.values()))['final_wrong'])} seeds, all three hazards (min-max)")
    for name, x in s.items():
        out.append(f"   {name:<40} revenue lost {min(x['dropped_pct']):>5}-{max(x['dropped_pct']):<5}% "
                   f"underground {min(x['under_dropped_pct']):>5}-{max(x['under_dropped_pct']):<5}% "
                   f"final wrong {int(min(x['final_wrong'])):>3}-{int(max(x['final_wrong'])):<4}"
                   f"wait p99 {hm(min(x['lat_p99']))}-{hm(max(x['lat_p99']))}")
    return out


if __name__ == "__main__":
    r = study()
    s = seeds()
    json.dump({"study": r, "seeds": s}, open("results.json", "w"), indent=1)
    out = lines(r, s)
    open("evidence.txt", "w").write("\n".join(out) + "\n")
    print("\n".join(out))
