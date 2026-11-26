"""Write evidence.txt and results.json. Every number in the README comes from here. Seeded, fictional."""

from __future__ import annotations

import json
from typing import Any, Dict, List

import explore as E

REAL = ["csv module", "pandas read_csv", "polars read_csv", "pyarrow read_csv", "duckdb read_csv"]


def study() -> Dict[str, Any]:
    rows = E.make_feed()
    kinds = {
        "comma": sum(1 for r in rows if r[1] and "," in r[1]),
        "quote": sum(1 for r in rows if r[1] and '"' in r[1]),
        "line break": sum(1 for r in rows if r[1] and "\n" in r[1]),
        "trailing backslash": sum(1 for r in rows if r[1] and r[1].endswith("\\")),
        "empty": sum(r[1] == "" for r in rows),
        "null": sum(r[1] is None for r in rows),
    }
    return {"matrix": E.matrix(), "feed": E.feed_study(rows), "n_rows": len(rows), "kinds": kinds}


def seeds(n: int = 30) -> Dict[str, List[int]]:
    """The two silent failures over 30 feeds: non-blank notes a backslash-escaped file changes with the row count
    intact (blank notes excluded, so the empty/null collapse every writer shares is not counted), and the extra rows
    a naive join hands the csv module."""
    changed, extra = [], []
    for s in range(1, n + 1):
        rows = E.make_feed(seed=s)
        got = E.READERS["csv module"](E.WRITERS["csv backslash"](rows))
        changed.append(sum(a != b for a, b in zip(got, rows) if b[1]) if len(got) == len(rows) else -1)
        extra.append(len(E.READERS["csv module"](E.WRITERS["naive join"](rows))) - len(rows))
    return {"backslash_changed": changed, "naive_extra_rows": extra}


def score(m: Dict[str, Any], w: str, r: str) -> int:
    return sum(v == "ok" for v in m[w][r].values())


def lines(r: Dict[str, Any], s: Dict[str, Any]) -> List[str]:
    m, fd, n = r["matrix"], r["feed"], r["n_rows"]
    fx, rd = list(E.FIXTURES), list(E.READERS)
    out = [f"csv-quote-writer evidence: {len(m)} writers x {len(rd)} readers x {len(fx)} awkward values, plus a "
           f"{n:,}-row ticket export seeded Generator(216). Every value fictional.", ""]
    out.append(f"1. Values that come back exactly, of {len(fx)} (writer down, reader across)")
    out.append(f"   {'writer':<19}" + "".join(f"{x.split()[0][:8]:>9}" for x in rd))
    for w in m:
        out.append(f"   {w:<19}" + "".join(f"{score(m, w, x):>9}" for x in rd))
    out.append("")
    out.append("2. What breaks, per writer, in all five real readers (naive split excluded)")
    for w in m:
        bad = [f for f in fx if all(m[w][x][f] != "ok" for x in REAL)]
        kinds = sorted({m[w][x][f] for f in bad for x in REAL})
        out.append(f"   {w:<19} {', '.join(bad) if bad else '-'}" + (f"  [{'/'.join(kinds)}]" if bad else ""))
    keep = [f"{w} -> {x}" for w in m for x in rd if m[w][x]["empty string"] == "ok" and m[w][x]["missing (null)"] == "ok"]
    out.append(f"   pairs that keep BOTH empty string and null apart: {len(keep)} of {len(m) * len(rd)}: "
               + "; ".join(keep))
    out.append("")
    k = r["kinds"]
    out.append(f"3. The ticket export: {n:,} rows; notes with a comma {k['comma']}, a quote {k['quote']}, a line "
               f"break {k['line break']}, a trailing backslash {k['trailing backslash']}, empty {k['empty']}, "
               f"null {k['null']}")
    out.append(f"   {'writer':<19}" + "".join(f"{x.split()[0][:8]:>15}" for x in rd) + "   (rows read / rows intact)")
    for w in fd:
        cells = []
        for x in rd:
            v = fd[w][x]
            cells.append(f"{'refused':>15}" if v["raised"] else f"{v['rows']:>8,}/{v['intact']:<6,}")
        out.append(f"   {w:<19}" + "".join(cells))
    bs = fd["csv backslash"]
    lost = sorted({fd["csv module"][x]["intact"] - bs[x]["intact"] for x in REAL})
    out.append(f"   csv backslash: every real reader returns {n:,} rows, no error, and intact rows fall by "
               f"{'/'.join(map(str, lost))} against the csv module writer (every quoted note + every trailing backslash)")
    out.append("")
    c, e = s["backslash_changed"], s["naive_extra_rows"]
    out.append("4. Over 30 seeds")
    out.append(f"   csv backslash -> csv module: row count right in {sum(x >= 0 for x in c)} of 30, non-blank notes "
               f"changed {min(c)}-{max(c)} per {n:,}")
    out.append(f"   naive join -> csv module: {min(e)}-{max(e)} extra rows per {n:,}")
    return out


def main() -> None:
    r, s = study(), seeds()
    out = lines(r, s)
    open("evidence.txt", "w").write("\n".join(out) + "\n")
    json.dump({"study": r, "seeds": s}, open("results.json", "w"), indent=1, default=str)
    print("\n".join(out))


if __name__ == "__main__":
    main()
