"""Write evidence.txt and results.json. Every number in the README comes from here. Seeded, fictional."""

from __future__ import annotations

import json
import platform
import subprocess
from concurrent.futures import ThreadPoolExecutor
from typing import Any, Dict, List

import explore as E
import numpy as np

SEED, SEEDS = 224, range(1, 31)


def versions() -> str:
    import pandas
    import polars

    node = subprocess.run([E.NODE, "--version"], capture_output=True, text=True).stdout.strip() if E.NODE else "absent"
    return (f"Python {platform.python_version()}, pandas {pandas.__version__}, polars {polars.__version__}, "
            f"Node {node}, {platform.system()} {platform.machine()}")


def one_seed(seed: int, a: int, b: int) -> Dict[str, Any]:
    rows = E.make_orders(np.random.default_rng(seed))
    again = rows[-E.N_REDELIVERED:]
    return {"redelivery": E.redelivery(rows, a, b), "pinned": E.redelivery(rows, 0, 0), "languages": E.two_languages(rows),
            "shape": {"a null note": sum(r["note"] is None for r in again), "1+ tags": sum(len(r["tags"]) >= 1 for r in again),
                      "2+ tags": sum(len(r["tags"]) >= 2 for r in again),
                      "an accented name": sum(any(ord(c) > 127 for c in r["customer"]) for r in again)}}


def run() -> Dict[str, Any]:
    with ThreadPoolExecutor(6) as ex:
        seeds = list(ex.map(lambda s: one_seed(s, s, s + 100), SEEDS))
    return {"versions": versions(), "notes": E.RECIPE_NOTES, "probe": E.probe(), "collisions": E.collisions(),
            "main": one_seed(SEED, 1, 2), "seeds": seeds}


def rng_(xs: List[Any]) -> str:
    if any(isinstance(x, str) for x in xs):
        return "error"
    lo, hi = min(xs), max(xs)
    return f"{lo:,}" if lo == hi else f"{lo:,}-{hi:,}"


def fmt(v: Any) -> str:
    return f"{v:,}" if isinstance(v, int) else str(v)


def grid(L: List[str], table: Dict[str, Dict[str, Any]], width: int = 31) -> None:
    cols = list(next(iter(table.values())))
    for i, c in enumerate(cols):
        L.append(f"      [{chr(65 + i)}] {c}")
    L.append("      " + " " * width + "".join(f"{'[' + chr(65 + i) + ']':>30}" for i in range(len(cols))))
    for name, row in table.items():
        L.append(f"      {name:<{width}}" + "".join(f"{fmt(row[c]):>30}" for c in cols))


def write(res: Dict[str, Any]) -> str:
    m, n = res["main"], E.N_REDELIVERED
    L: List[str] = [f"hash-stability evidence - {res['versions']}", ""]
    L.append("RECIPES")
    for name, note in res["notes"].items():
        L.append(f"      {name:<31} {note}")
    L.append("")
    L.append(f"1) ONE RECORD {E.FLAT}")
    L.append(f"   new process = distinct keys over {len(E.PROBE_SEEDS)} interpreters, PYTHONHASHSEED 1..{len(E.PROBE_SEEDS)};"
             " [C] is per process; [D]-[F] change the input inside one process")
    grid(L, res["probe"])
    L.append("")
    L.append("2) TWO DIFFERENT RECORDS, ONE PROCESS: DO THEY GET DIFFERENT KEYS?")
    grid(L, res["collisions"])
    L.append("")
    L.append(f"3) RE-DELIVERY, Generator({SEED}): {E.N_DAY1:,} fictional orders keyed on day 1 (PYTHONHASHSEED=1); the last {n:,}")
    L.append(f"   are sent again on day 2 to a new process (PYTHONHASHSEED=2). Cells: re-delivered rows, of {n:,}, whose key is new")
    L.append("   (each would be inserted as a duplicate). Zero is the right answer.")
    L.append("   re-delivered rows with " + ", ".join(f"{k}: {v:,}" for k, v in m["shape"].items()))
    grid(L, m["redelivery"])
    L.append("")
    L.append("4) THE SAME, PYTHONHASHSEED=0 PINNED IN BOTH PROCESSES")
    grid(L, m["pinned"])
    L.append("")
    lang = m["languages"]
    if lang:
        L.append(f"5) PYTHON AND NODE READ THE SAME JSON FILE ({lang['rows']:,} orders, tags as a sorted list): rows where both keys agree")
        for name, v in lang["agree"].items():
            L.append(f"      {name:<31} {v:>6,}   Node side: {E.NODE_EQUIVALENT[name]}")
        L.append("      rows with " + ", ".join(f"{k[10:]}: {lang[k]:,}" for k in lang if k.startswith("rows with")))
        L.append("      one float, three printed forms:   Python repr / json.dumps / JSON.stringify")
        for a, b, c in lang["numbers"]:
            L.append(f"          {a:<26} {b:<26} {c}")
    else:
        L.append("5) PYTHON AND NODE: skipped, no node binary on this machine")
    L.append("")
    L.append("6) 30 SEEDS (orders Generator(s), day 1 PYTHONHASHSEED=s, day 2 PYTHONHASHSEED=s+100), min-max of the same cells")
    for title, key in (("re-delivery, new hash seed", "redelivery"), ("re-delivery, PYTHONHASHSEED=0 in both", "pinned")):
        L.append(f"   {title}")
        grid(L, {name: {c: rng_([s[key][name][c] for s in res["seeds"]]) for c in m[key][name]} for name in m[key]})
    if lang:
        L.append("   Python and Node agree on")
        for name in lang["agree"]:
            L.append(f"      {name:<31} {rng_([s['languages']['agree'][name] for s in res['seeds']])}")
    return "\n".join(L) + "\n"


if __name__ == "__main__":
    res = run()
    txt = write(res)
    open("evidence.txt", "w").write(txt)
    json.dump(res, open("results.json", "w"), indent=1, default=str)
    print(txt)
