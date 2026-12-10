"""Write evidence.txt and results.json. Every number in the README comes from here. Seeded, fictional."""

from __future__ import annotations

import json
import platform
import sqlite3
from typing import Any, Dict, List

import explore as E

VARIANTS = {"clean log": (), "retry queue only": ("retry queue",), "ops replay only": ("ops replay",),
            "consumer crash only": ("consumer crash",), "all three": tuple(E.HAZARDS)}
WINDOWS = [0, 100, 500, 1000, 5000, 10000, None]


def wrong(name: str, v: Dict[str, int]) -> int:
    return v["stale"] + v["zombie"] + v["missing"] if name.startswith("mirror") else v["accounts_wrong"]


def study() -> Dict[str, Any]:
    return {"variants": {k: E.run(226, hz) for k, hz in VARIANTS.items()},
            "windows": E.window_sweep(226, WINDOWS)}


def seeds(n: int = 30) -> Dict[str, Dict[str, List[int]]]:
    out: Dict[str, Dict[str, List[int]]] = {a: {"wrong": [], "net": []} for a in E.APPLIERS}
    for s in range(1, n + 1):
        r = E.run(s)
        for a, v in r["appliers"].items():
            out[a]["wrong"].append(wrong(a, v))
            out[a]["net"].append(v.get("over", 0) - v.get("under", 0))
    return out


def lines(r: Dict[str, Any], s: Dict[str, Dict[str, List[int]]]) -> List[str]:
    v = r["variants"]
    allv = v["all three"]
    out = [f"cdc-replay evidence: {allv['events']:,} change events on 2,000 accounts (Generator(226)), "
           f"{len(E.APPLIERS)} appliers in SQLite {sqlite3.sqlite_version} (Python {platform.python_version()}), "
           "each hazard alone and all three, a dedupe-window sweep and 30 seeds. Every value fictional.", ""]

    out.append("1. Each hazard alone. Mirror: rows wrong (stale / zombie / missing). Ledger: accounts wrong, "
               "net money error")
    out.append(f"   {'applier':<38}" + "".join(f"{k:>22}" for k in VARIANTS))
    for a in E.APPLIERS:
        cells = []
        for k in VARIANTS:
            x = v[k]["appliers"][a]
            if a.startswith("mirror"):
                cells.append(f"{x['stale']}/{x['zombie']}/{x['missing']}")
            else:
                cells.append(f"{x['accounts_wrong']} {x['over'] - x['under']:+,}")
        out.append(f"   {a:<38}" + "".join(f"{c:>22}" for c in cells))
    out.append("   log sizes: " + "; ".join(f"{k} {v[k]['log']:,} messages ({v[k]['kinds']['retry']} retried late, "
                                           f"{v[k]['kinds']['ops replay']:,} re-sent), {v[k]['crashes']} crashes"
                                           for k in VARIANTS))
    out.append("")

    out.append(f"2. All three hazards: {allv['open_accounts']:,} open accounts, ledger true total "
               f"{allv['true_total']:,}")
    out.append(f"   {'applier':<38}{'wrong':>7}{'over':>12}{'under':>10}{'messages applied':>18}{'txns':>6}{'ids held':>10}")
    for a, x in allv["appliers"].items():
        out.append(f"   {a:<38}{wrong(a, x):>7}{x.get('over', 0):>12,}{x.get('under', 0):>10,}"
                   f"{x['applied']:>18,}{x['transactions']:>6}{x['ids_held']:>10,}")
    out.append("")

    out.append("3. What exactly-once costs: event ids the dedupe table holds against what still double-counts "
               "(all three hazards)")
    for w, x in r["windows"].items():
        out.append(f"   window {w:>9} messages: holds {x['ids_held']:>6,} ids, {x['accounts_wrong']:>4} accounts "
                   f"wrong, over {x['over']:>10,}, under {x['under']:>7,}")
    out.append("")

    out.append(f"4. Over {len(next(iter(s.values()))['wrong'])} seeds, all three hazards: rows or accounts wrong "
               "and net money error (min-max)")
    for a, x in s.items():
        net = f"   net {min(x['net']):+,} to {max(x['net']):+,}" if a.startswith("ledger") else ""
        out.append(f"   {a:<38} wrong {min(x['wrong']):>4}-{max(x['wrong']):<5}{net}")
    return out


if __name__ == "__main__":
    r = study()
    s = seeds()
    json.dump({"study": r, "seeds": s}, open("results.json", "w"), indent=1)
    out = lines(r, s)
    open("evidence.txt", "w").write("\n".join(out) + "\n")
    print("\n".join(out))
