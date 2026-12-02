"""Write evidence.txt and results.json. Every number in the README comes from here. Seeded, fictional."""

from __future__ import annotations

import json
import shutil
import tempfile
from typing import Any, Dict, List

import explore as E


def seeds(n: int = 30, size: int = 2000) -> Dict[str, Dict[str, List[int]]]:
    """Over n seeded streams of `size` names: per guard, hostile names it lets out and legit names it refuses."""
    out: Dict[str, Dict[str, List[int]]] = {g: {"escaped": [], "refused": []} for g in E.GUARDS}
    root = tempfile.mkdtemp(prefix="path-joiner-seeds-")
    try:
        base = E.make_tree(root)
        for s in range(1, n + 1):
            g = E.guard_study(E.make_names(size, s), base)
            for name, gg in g["guards"].items():
                esc, ref = E.slipped(gg, g["truth"])
                out[name]["escaped"].append(esc)
                out[name]["refused"].append(ref)
    finally:
        shutil.rmtree(root)
    return out


def lines(r: Dict[str, Any], s: Dict[str, Dict[str, List[int]]]) -> List[str]:
    jm, g, um = r["joiners"], r["guards"], r["urls"]
    js = list(next(iter(jm.values())))
    t = g["truth"]
    n_att = sum(t[k]["n"] for k in E.ATTACK)
    n_leg = sum(t[k]["n"] for k in E.LEGIT)
    out = [f"path-joiner evidence: {len(js)} path joiners x {len(jm)} names, {len(g['guards'])} containment guards "
           f"on {r['n']:,} upload names (Generator(218)) against a real directory tree with a symlink, "
           f"{len(next(iter(um.values())))} URL joiners x {len(um)} refs. Every value fictional.", ""]

    out.append(f"1. Where join('{E.BASE}', name) lands once the OS collapses .. "
               "(I = inside, B = the folder itself, E = escapes, R = refused)")
    out.append(f"   {'name':<26}" + "".join(f"{i + 1:>3}" for i in range(len(js))))
    for f, row in jm.items():
        out.append(f"   {f:<26}" + "".join(f"{row[j]['where'][0].upper():>3}" for j in js))
    for i, j in enumerate(js):
        esc = sum(jm[f][j]["where"] == "escapes" for f in jm)
        out.append(f"   {i + 1:>2} = {j:<26} escapes on {esc} of {len(jm)}")
    ab = jm["absolute second arg"]
    out.append("   absolute second arg: " + "; ".join(f"{j} -> {ab[j]['result']}" for j in js
                                                      if j in ("os.path.join (posix)", "node path.join",
                                                               "f-string base/name", "node path.resolve")))
    out.append("")

    out.append(f"2. Guards on {r['n']:,} names: {n_leg:,} legit, {n_att} hostile "
               f"(ground truth = realpath inside realpath(base), symlinks followed)")
    kinds = list(E.ATTACK)
    out.append(f"   {'guard':<30}{'escaped':>8}{'legit refused':>15}  hostile accepted by kind: "
               + ", ".join(f"{k} ({t[k]['n']})" for k in kinds))
    for name, gg in g["guards"].items():
        esc, ref = E.slipped(gg, t)
        out.append(f"   {name:<30}{esc:>8}{ref:>15}  " + " ".join(f"{gg[k]['accepted']:>4}" for k in kinds))
    for rname, rw in g["rewriters"].items():
        out.append(f"   rewriter {rname}: {rw['attacks_inside']} of {rw['attacks']} hostile names land inside, "
                   f"{rw['changed']} of {rw['legit']:,} legit names changed")
    out.append("")

    out.append(f"3. Over {len(next(iter(s.values()))['escaped'])} seeded streams of {r['n']:,} names: "
               "hostile names let out (min-max) and legit names refused")
    for name, v in s.items():
        out.append(f"   {name:<30} escaped {min(v['escaped']):>3}-{max(v['escaped']):<4} "
                   f"refused {min(v['refused']):>3}-{max(v['refused'])}")
    out.append("")

    out.append(f"4. URL joiners on base {E.CDN} (after the server collapses dot segments)")
    for f, row in um.items():
        out.append(f"   {f:<20} " + "; ".join(f"{j}: {v['where']}" for j, v in row.items()))
    return out


if __name__ == "__main__":
    r = E.study()
    s = seeds()
    out = lines(r, s)
    open("evidence.txt", "w").write("\n".join(out) + "\n")
    json.dump({"study": r, "seeds": s}, open("results.json", "w"), indent=1, ensure_ascii=False)
    print("\n".join(out))
