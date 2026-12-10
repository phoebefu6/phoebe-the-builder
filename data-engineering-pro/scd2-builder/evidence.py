"""Run the study and write evidence.txt + results.json. Seeded: Generator(225) for the main world, seeds 1-30 for the spread."""

from __future__ import annotations

import json
from typing import Any, Dict, List

import explore as E

MAIN_SEED = 225
SEEDS = list(range(1, 31))


def run() -> Dict[str, Any]:
    world = E.make_world(MAIN_SEED)
    return {"shape": E.shape(world),
            "clean": E.study(MAIN_SEED, ()),
            "single": {h: E.study(MAIN_SEED, (h,)) for h in E.HAZARDS},
            "main": {name: E.score(E.build(name, world), world) for name in E.NAMES},
            "seeds": [E.study(s) for s in SEEDS]}


def _table(head: List[str], rows: List[List[Any]]) -> str:
    cells = [[f"{v:,}" if isinstance(v, int) else str(v) for v in r] for r in rows]
    w = [max(len(x[i]) for x in [head] + cells) for i in range(len(head))]
    fmt = lambda r: "  ".join(v.ljust(w[i]) if i == 0 else v.rjust(w[i]) for i, v in enumerate(r))  # noqa: E731
    return "\n".join("   " + fmt(r) for r in [head] + cells)


def write(r: Dict[str, Any]) -> str:
    q = r["main"][E.NAMES[0]]["as-of questions"]
    out = ["SCD2 builders: seven ways to keep customer history, scored against the true history",
           f"main world Generator({MAIN_SEED}), spread over seeds {SEEDS[0]}-{SEEDS[-1]}; SQL builders run in SQLite, fictional data", ""]
    out += ["1) The history that was generated", _table(["", "count"], [[k, v] for k, v in r["shape"].items()]), ""]
    out += ["2) Clean history (no hazard switched on): the fixture every builder passes",
            _table(["builder", "versions lost", "rows minus true versions", "wrong as-of answers"],
                   [[n, s["versions lost"], s["rows minus true versions"], s["wrong as-of answers"]] for n, s in r["clean"].items()]), ""]
    for i, key in enumerate(["wrong as-of answers", "versions lost", "rows minus true versions"]):
        out += [f"{3 + i}) One hazard at a time: {key}" + (f" (of {q:,} customer-days)" if i == 0 else ""),
                _table(["builder"] + E.HAZARDS, [[n] + [r["single"][h][n][key] for h in E.HAZARDS] for n in E.NAMES]), ""]
    keys = ["rows", "versions lost", "rows minus true versions", "customers with a wrong current row", "customers with overlapping rows",
            "customers with a wrong answer on some day", "wrong as-of answers"]
    heads = ["rows", "versions lost", "rows - truth", "wrong current", "overlapping", "customers hit", "wrong as-of"]
    out += [f"6) Every hazard at once ({r['shape']['true versions']:,} true versions, {q:,} as-of questions)",
            _table(["builder"] + heads, [[n] + [r["main"][n][k] for k in keys] for n in E.NAMES]), ""]
    out += [f"7) Over {len(r['seeds'])} seeds, every hazard at once: lowest-highest",
            _table(["builder", "versions lost", "wrong as-of answers", "wrong current"],
                   [[n] + [f"{min(s[n][k] for s in r['seeds']):,}-{max(s[n][k] for s in r['seeds']):,}"
                           for k in ("versions lost", "wrong as-of answers", "customers with a wrong current row")]
                    for n in E.NAMES])]
    return "\n".join(out) + "\n"


if __name__ == "__main__":
    res = run()
    text = write(res)
    open("evidence.txt", "w").write(text)
    json.dump(res, open("results.json", "w"), indent=1)
    print(text)
