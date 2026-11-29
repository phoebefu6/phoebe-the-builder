"""Write evidence.txt and results.json. Every number in the README comes from here. Seeded, fictional."""

from __future__ import annotations

import json
from typing import Any, Dict, List

import explore as E

SPEC_MERGERS = ["PyYAML safe_load (C)", "ruamel safe", "omegaconf"]


def study() -> Dict[str, Any]:
    fleet = E.make_fleet()
    fixed = dict(fleet, text=E.nested_anchor_fix(fleet))
    return {"matrix": E.matrix(), "alias": E.alias_sharing(), "fleet": E.fleet_study(fleet),
            "fixed": E.fleet_study(fixed), "cap": E.alias_cap(fleet) if E.node_available() else None,
            "node": E.node_available()}


def seeds(n: int = 30) -> Dict[str, List[int]]:
    """Over n fleets of 300 services: services a merging reader gets exactly right (PyYAML safe_load), services
    with a nested override (all lose keys there), and services a 1.2 reader gets right (yamlcore: always 0)."""
    exact, nested, core = [], [], []
    for s in range(1, n + 1):
        fl = E.make_fleet(seed=s)
        got = E.PY_READERS["PyYAML safe_load (C)"](fl["text"])["services"]
        c = E.PY_READERS["yamlcore (1.2)"](fl["text"])["services"]
        exact.append(sum(got[k] == w for k, w in fl["intended"].items()))
        core.append(sum({a: b for a, b in c[k].items() if a != "<<"} == w for k, w in fl["intended"].items()))
        nested.append(sum(any(isinstance(v, dict) for v in o.values()) for o in fl["overrides"].values()))
    return {"exact": exact, "nested": nested, "core_exact": core}


def lines(r: Dict[str, Any], s: Dict[str, Any]) -> List[str]:
    m, fl, fx = r["matrix"], r["fleet"], r["fixed"]
    rd = list(next(iter(m.values())))
    meta = fl["_meta"]
    out = [f"yaml-merge-key evidence: {len(rd)} YAML readers x {len(m)} merge-key fixtures, plus a "
           f"{meta['services']}-service config fleet seeded Generator(217). Every value fictional.", ""]
    out.append("1. What each reader makes of `p` (S = what the YAML 1.1 merge spec says, L = kept << as a plain key "
               "and merged nothing, R = refused, O = something else)")
    out.append(f"   {'fixture':<22}" + "".join(f"{i + 1:>3}" for i in range(len(rd))))
    for f in m:
        out.append(f"   {f:<22}" + "".join(f"{m[f][x]['verdict'][0].upper():>3}" for x in rd))
    for i, x in enumerate(rd):
        sc = sum(m[f][x]["verdict"] == "spec" for f in m)
        out.append(f"   {i + 1:>2} = {x:<26} {sc} of {len(m)} as spec")
    out.append("")
    merge = [x for x in rd if m["override after <<"][x]["verdict"] == "spec"]
    lit = [x for x in rd if m["override after <<"][x]["verdict"] == "literal"]
    ref = [x for x in rd if m["override after <<"][x]["verdict"] == "refuse"]
    out.append(f"2. Three camps on a plain `<<: *defaults`: merge {len(merge)}, keep << as a key {len(lit)}, refuse "
               f"{len(ref)}")
    out.append(f"   merge:   {', '.join(merge)}")
    out.append(f"   literal: {', '.join(lit)}")
    out.append(f"   refuse:  {', '.join(ref)}")
    nested = sorted({json.dumps(m["nested override"][x]["p"]) for x in merge})
    out.append(f"   nested override under every merging reader: p = {' / '.join(nested)} (port dropped: merge is shallow)")
    two = {x: m["two << keys"][x]["p"] for x in rd}
    out.append("   two << keys in one mapping: " + "; ".join(
        f"{x} {'refused' if v == E.REFUSED else json.dumps(v)}" for x, v in two.items()))
    shared = [x for x, v in r["alias"].items() if v]
    out.append(f"   one anchor behind two aliases is ONE object (mutate p.db, q.db changes) in {len(shared)} of "
               f"{sum(v is not None for v in r['alias'].values())} readers that load it; copies in: "
               + ", ".join(x for x, v in r["alias"].items() if v is False))
    out.append("")
    out.append(f"3. The fleet: {meta['services']} services merge one `defaults` anchor; {meta['nested']} override one key "
               f"inside db or cache; {meta['settings']:,} settings the authors meant")
    out.append(f"   {'reader':<27}{'exact':>8}{'missing':>9}{'wrong':>7}{'no timeout':>12}   nested exact")
    for x in rd:
        v = fl[x]
        if v["refused"]:
            out.append(f"   {x:<27}{'refused (' + v['refused'] + ')':>36}")
        else:
            out.append(f"   {x:<27}{v['exact']:>8}{v['missing']:>9}{v['wrong']:>7}{v['top_missing']:>12}   "
                       f"{v['nested_exact']} of {meta['nested']}")
    if r["cap"] is not None:
        out.append(f"   yaml (eemeli) refuses once one anchor is aliased 100 times: it accepts the first {r['cap']} "
                   f"services and refuses the file at {r['cap'] + 1}; maxAliasCount: -1 lifts it")
    ok = [x for x in rd if fx[x]["exact"] == meta["services"]]
    out.append(f"   fix inside YAML (anchor db and cache, merge them at the nested level too): "
               f"{len(ok)} of {len(rd)} readers exact on all {meta['services']}: {', '.join(ok)}")
    out.append("")
    e, nn, c = s["exact"], s["nested"], s["core_exact"]
    out.append(f"4. Over {len(e)} seeds ({meta['services']} services each)")
    out.append(f"   merging reader exact {min(e)}-{max(e)}; every miss is a nested override "
               f"({'yes' if all(a + b == meta['services'] for a, b in zip(e, nn)) else 'NO'}: exact + nested = "
               f"{meta['services']} in all {len(e)})")
    out.append(f"   1.2 reader (yamlcore) exact {min(c)}-{max(c)}")
    return out


def main() -> None:
    r, s = study(), seeds()
    out = lines(r, s)
    open("evidence.txt", "w").write("\n".join(out) + "\n")
    json.dump({"study": r, "seeds": s}, open("results.json", "w"), indent=1, default=str)
    print("\n".join(out))


if __name__ == "__main__":
    main()
