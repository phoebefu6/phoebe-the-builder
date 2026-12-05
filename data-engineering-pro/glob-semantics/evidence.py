"""Write evidence.txt and results.json. Every number in the README comes from here. Seeded, fictional."""

from __future__ import annotations

import json
import platform
import subprocess
from typing import Any, Dict, List

import explore as E


def versions() -> str:
    def first(argv: List[str]) -> str:
        return subprocess.run(argv, capture_output=True, text=True).stdout.splitlines()[0]

    bash = first(["/bin/bash", "--version"]).split("version ")[1].split("(")[0]
    zsh_v = first(["zsh", "--version"]).split()[1]
    git = first(["git", "--version"]).split()[2]
    return (f"Python {platform.python_version()}, pathspec {E.pathspec.__version__}, /bin/bash {bash}, "
            f"zsh {zsh_v}, git {git}, {platform.system()}")


def study() -> Dict[str, Any]:
    fx = E.fixed_probe()
    res = {p: {m: (v if isinstance(v, str) else sorted(v)) for m, v in row.items()} for p, row in fx["results"].items()}
    return {"case_insensitive_fs": fx["case_insensitive_fs"], "fixed": res, "scored": E.scored(219)}


def seeds(n: int = 30) -> Dict[str, Dict[str, Dict[str, List[int]]]]:
    """Per intent, per matcher: files missed and extra over n seeded repos."""
    out: Dict[str, Dict[str, Dict[str, List[int]]]] = {}
    for s in range(1, n + 1):
        r = E.scored(s)
        for label, row in r["intents"].items():
            for m, v in row["matchers"].items():
                d = out.setdefault(label, {}).setdefault(m, {"missed": [], "extra": [], "want": []})
                d["missed"].append(v.get("missed", -1))
                d["extra"].append(v.get("extra", -1))
                d["want"].append(row["want"])
    return out


def lines(r: Dict[str, Any], s: Dict[str, Any], ver: str) -> List[str]:
    fx, sc = r["fixed"], r["scored"]
    ms = list(next(iter(fx.values())))
    diff, total = E.disagreements(fx)
    out = [f"glob-semantics evidence: {len(ms)} matchers x {len(fx)} patterns on a {len(E.FIXED_TREE)}-file tree, "
           f"then 2 job intents on a {sc['files']:,}-file repo (Generator(219), {sc['csv']:,} CSVs) and 30 seeds. "
           "Every value fictional.",
           f"   ran on: {ver}; filesystem case-insensitive: {r['case_insensitive_fs']}", ""]

    out.append(f"1. Files each matcher returns ({diff} of {total} pattern x matcher-pair cells disagree)")
    for p, row in fx.items():
        groups: Dict[str, List[str]] = {}
        for m, v in row.items():
            key = "ERROR (" + v.split(": ", 2)[-1] + ")" if isinstance(v, str) else ", ".join(v) or "(nothing)"
            groups.setdefault(key, []).append(m)
        out.append(f"   pattern {p!r}: {len(groups)} different answers")
        for key, who in sorted(groups.items(), key=lambda kv: -len(kv[1])):
            n = 0 if key.startswith(("(", "ERROR")) else key.count(", ") + 1
            out.append(f"     {n:>2} files <- {'; '.join(who)}")
            out.append(f"              {key}")
    out.append("")

    for k, (label, row) in enumerate(sc["intents"].items()):
        out.append(f"{2 + k}. Intent '{label}' as {row['pattern']!r}: {row['want']} files wanted "
                   f"({', '.join(f'{kk} {v}' for kk, v in row['by_kind_want'].items())})")
        out.append(f"   {'matcher':<24}{'matched':>8}{'missed':>8}{'extra':>7}  missed / extra by kind")
        for m, v in row["matchers"].items():
            if "error" in v:
                out.append(f"   {m:<24}  {v['error']}")
                continue
            why = "; ".join([f"-{n} {kk}" for kk, n in v["missed_by_kind"].items()]
                            + [f"+{n} {kk}" for kk, n in v["extra_by_kind"].items()])
            out.append(f"   {m:<24}{v['matched']:>8}{v['missed']:>8}{v['extra']:>7}  {why or 'exact'}")
        out.append("")

    out.append(f"4. Over {len(next(iter(next(iter(s.values())).values()))['missed'])} seeded repos of 2,000 files: "
               "files missed and extra (min-max), exact = runs with zero of both")
    for label, row in s.items():
        out.append(f"   {label}")
        for m, v in row.items():
            exact = sum(a == 0 and b == 0 for a, b in zip(v["missed"], v["extra"]))
            out.append(f"     {m:<24} missed {min(v['missed']):>4}-{max(v['missed']):<4} "
                       f"extra {min(v['extra']):>3}-{max(v['extra']):<4} exact {exact:>2}/{len(v['missed'])}")
    return out


if __name__ == "__main__":
    ver = versions()
    r = study()
    s = seeds()
    out = lines(r, s, ver)
    open("evidence.txt", "w").write("\n".join(out) + "\n")
    json.dump({"versions": ver, "study": r, "seeds": s}, open("results.json", "w"), indent=1, ensure_ascii=False)
    print("\n".join(out))
