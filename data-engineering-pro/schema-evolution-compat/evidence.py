"""Write evidence.txt and results.json. Every number in the README comes from here. Seeded, fictional."""

from __future__ import annotations

import json
import platform
from typing import Any, Dict, List

import explore as E


def by_direction(res: Dict[str, Any]) -> Dict[str, List[str]]:
    """Registry verdict per (change, direction) against the four readers taken together."""
    out: Dict[str, List[str]] = {"safe, a reader went wrong": [], "safe, all four exact": [],
                                 "break, all four exact": [], "break, a reader went wrong": []}
    for name, c in res.items():
        for d in ("backward", "forward"):
            all_exact = all(c[d][f]["outcome"] == "EXACT" for f in E.FORMATS)
            key = f"{c['registry'][d]}, {'all four exact' if all_exact else 'a reader went wrong'}"
            out[key].append(f"{name} ({d})")
    return out


def per_format(res: Dict[str, Any]) -> Dict[str, Dict[str, int]]:
    out = {f: {"EXACT": 0, "REFUSED": 0, "NEEDLESS": 0, "SILENT": 0, "silent_rows": 0} for f in E.FORMATS}
    for c in res.values():
        for d in ("backward", "forward"):
            for f in E.FORMATS:
                out[f][c[d][f]["outcome"]] += 1
                out[f]["silent_rows"] += c[d][f]["wrong"]
    return out


def seeds(n: int = 30) -> Dict[str, Any]:
    labels, silent = set(), {}
    for s in range(1, n + 1):
        r = E.run(s)
        labels.add(json.dumps({k: {d: {f: v[d][f]["outcome"] for f in E.FORMATS} for d in ("backward", "forward")}
                               for k, v in r.items()}, sort_keys=True))
        for k, v in r.items():
            for d in ("backward", "forward"):
                for f in E.FORMATS:
                    if v[d][f]["outcome"] == "SILENT" and v[d][f]["wrong"] < 1000:
                        silent.setdefault(f"{k} / {d} / {f}", []).append(v[d][f]["wrong"])
    return {"distinct_outcome_grids": len(labels), "partial_silent_rows": silent}


def build() -> tuple:
    """(evidence text, results payload). Pure: the notebook calls this, only main() writes files."""
    res = E.run(228)
    t, dirs, fmt, sd = E.tally(res), by_direction(res), per_format(res), seeds()
    L: List[str] = [f"schema-evolution-compat evidence - seed 228, 1,000 orders per batch, python {platform.python_version()}",
                    "Reads: EXACT = every row as intended; REFUSED = raised, and some row had to be refused;",
                    "NEEDLESS = raised although every row was readable; SILENT = no error, (n) rows wrong.", ""]
    L.append("1. Twelve changes, both directions, four real readers")
    for name, c in res.items():
        for d in ("backward", "forward"):
            cells = "  ".join(f"{f} {c[d][f]['outcome']}" + (f"({c[d][f]['wrong']})" if c[d][f]["wrong"] else "")
                              for f in E.FORMATS)
            L.append(f"   {name:22s} {d:8s} registry {c['registry'][d]:5s} | {cells}")
    L.append("")
    L.append("2. The Day 98 registry verdict against the readers, per (change, direction, format) cell")
    L.append(f"   {t['cells']} cells: agree {t['agree']}, said safe but SILENT {t['safe_but_silent']}, "
             f"said safe but refused {t['safe_but_refused']}, said break but EXACT {t['break_but_exact']}")
    L.append("")
    L.append("3. Per (change, direction), all four readers together")
    for k, v in dirs.items():
        L.append(f"   registry {k}: {len(v)}" + (f" - {'; '.join(v)}" if v else ""))
    L.append("")
    L.append("4. Per format, over the 24 (change, direction) reads")
    for f, v in fmt.items():
        L.append(f"   {f:9s} EXACT {v['EXACT']:2d}  REFUSED {v['REFUSED']:2d}  NEEDLESS {v['NEEDLESS']:2d}  "
                 f"SILENT {v['SILENT']:2d}  silent rows {v['silent_rows']:,}")
    L.append("")
    L.append("5. Seeds 1-30")
    L.append(f"   distinct outcome grids across 30 seeds: {sd['distinct_outcome_grids']}")
    for k, v in sd["partial_silent_rows"].items():
        L.append(f"   {k}: silent rows {min(v)}-{max(v)} of 1,000 (median {sorted(v)[len(v) // 2]})")
    payload = {"tally": t, "by_direction": dirs, "per_format": fmt, "seeds": sd,
               "grid": {k: {d: v[d] for d in ("registry", "backward", "forward")} for k, v in res.items()}}
    return "\n".join(L) + "\n", payload


def main() -> None:
    txt, payload = build()
    open("evidence.txt", "w").write(txt)
    json.dump(payload, open("results.json", "w"), indent=1)
    print(txt)


if __name__ == "__main__":
    main()
