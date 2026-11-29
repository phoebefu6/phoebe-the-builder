"""The override did not apply: one YAML config with `<<: *defaults`, read by 12 YAML readers.

The merge key `<<` is a YAML 1.1 type (yaml.org/type/merge.html). YAML 1.2 dropped it from the core schema, so a
reader that follows 1.2 strictly keeps `<<` as an ordinary key and inherits nothing. Readers that do merge agree
the merge is SHALLOW: overriding one nested key replaces the whole nested mapping. Neither failure raises. This
module runs nine small fixtures and a fleet of service configs through every reader and records what came back.

Every value is fictional. The service fleet is seeded Generator(217).
"""

from __future__ import annotations

import copy
import json
import os
import shutil
import subprocess
import warnings
from typing import Any, Callable, Dict, List, Optional

import numpy as np
import yaml

warnings.filterwarnings("ignore")
HERE = os.path.dirname(os.path.abspath(__file__))
REFUSED = "<refused>"


# --- Python readers: text -> plain Python object ------------------------------------------------------------
def _ruamel(typ: Optional[str]) -> Callable[[str], Any]:
    def r(text: str) -> Any:
        from ruamel.yaml import YAML

        return YAML(typ=typ).load(text) if typ else YAML().load(text)

    return r


def _yamlcore(text: str) -> Any:
    import yamlcore

    return yaml.load(text, Loader=yamlcore.CoreLoader)


def _strict(text: str) -> Any:
    import strictyaml

    return strictyaml.dirty_load(text, allow_flow_style=True).data


def _omega(text: str) -> Any:
    from omegaconf import OmegaConf

    return OmegaConf.to_container(OmegaConf.create(text))


PY_READERS: Dict[str, Callable[[str], Any]] = {
    "PyYAML safe_load (C)": lambda t: yaml.load(t, Loader=getattr(yaml, "CSafeLoader", yaml.SafeLoader)),
    "PyYAML SafeLoader": lambda t: yaml.load(t, Loader=yaml.SafeLoader),
    "PyYAML BaseLoader": lambda t: yaml.load(t, Loader=yaml.BaseLoader),
    "ruamel round-trip": _ruamel(None),
    "ruamel safe": _ruamel("safe"),
    "yamlcore (1.2)": _yamlcore,
    "strictyaml": _strict,
    "omegaconf": _omega,
}
NODE_READERS = ["js-yaml load", "yaml parse", "yaml merge:true", "yaml version 1.1", "yaml merge, no alias cap"]
READERS = list(PY_READERS) + NODE_READERS


def _plain(o: Any) -> Any:
    """ruamel's CommentedMap and friends -> dict/list, preserving key order; non-JSON scalars -> str."""
    return json.loads(json.dumps(o, default=str))


def _shared(o: Any) -> Optional[bool]:
    """Mutate p.db.host and report whether q.db.host moved with it (one object behind both aliases)."""
    try:
        p, q = o["p"]["db"], o["q"]["db"]
    except (KeyError, TypeError):
        return None
    if not isinstance(p, dict):
        return None
    p["host"] = "X"
    return q.get("host") == "X"


def node_available() -> bool:
    return shutil.which("node") is not None and os.path.isdir(os.path.join(HERE, "node_modules", "yaml"))


def read_all(text: str) -> Dict[str, Dict[str, Any]]:
    """Every reader on one document: {reader: {"value": plain object or REFUSED, "shared": bool|None}}."""
    out: Dict[str, Dict[str, Any]] = {}
    for name, fn in PY_READERS.items():
        try:
            obj = fn(text)
            value = _plain(obj)
            out[name] = {"value": value, "shared": _shared(obj)}
        except Exception as e:  # noqa: BLE001 - a refusal is a result
            out[name] = {"value": REFUSED, "error": type(e).__name__, "shared": None}
    if node_available():
        res = subprocess.run(["node", os.path.join(HERE, "node_readers.js")], input=text, capture_output=True,
                             text=True, cwd=HERE, check=True)
        for name, v in json.loads(res.stdout).items():
            out[name] = ({"value": v["value"], "shared": v["shared"]} if v["ok"]
                         else {"value": REFUSED, "error": v["error"], "shared": None})
    return out


# --- fixtures: document, and what the YAML 1.1 merge spec says `p` should be ---------------------------------
FIXTURES: Dict[str, Dict[str, Any]] = {
    "override after <<": {"doc": "d: &d {a: 1, b: 2}\np:\n  <<: *d\n  b: 9\n", "spec": {"a": 1, "b": 9}},
    "override before <<": {"doc": "d: &d {a: 1, b: 2}\np:\n  b: 9\n  <<: *d\n", "spec": {"a": 1, "b": 9}},
    "<< list, first wins": {"doc": "x: &x {a: 1}\ny: &y {a: 2, b: 2}\np:\n  <<: [*x, *y]\n", "spec": {"a": 1, "b": 2}},
    "nested override": {"doc": "d: &d {db: {host: h, port: 5432}}\np:\n  <<: *d\n  db: {host: prod}\n",
                        "spec": {"db": {"host": "prod"}}},
    "explicit null": {"doc": "d: &d {a: 1}\np:\n  <<: *d\n  a:\n", "spec": {"a": None}},
    "quoted '<<' is a key": {"doc": "d: &d {a: 1}\np:\n  '<<': *d\n", "spec": {"<<": {"a": 1}}},
    "two << keys": {"doc": "x: &x {a: 1}\ny: &y {a: 2, b: 2}\np:\n  <<: *x\n  <<: *y\n", "spec": REFUSED},
    "<< of a list": {"doc": "l: &l [1, 2]\np:\n  <<: *l\n", "spec": REFUSED},
    "anchor redefined": {"doc": "a: &n 1\nb: &n 2\np: *n\n", "spec": 2},
}
ALIAS_DOC = "d: &d {host: h, port: 5432}\np: {db: *d}\nq: {db: *d}\n"


def verdict(value: Any, spec: Any) -> str:
    """'spec', 'refuse', 'literal' (kept << as a plain key: merged nothing), or 'other'."""
    if value == REFUSED:
        return "spec" if spec == REFUSED else "refuse"
    p = value.get("p") if isinstance(value, dict) else None
    if p == spec:
        return "spec"
    if isinstance(p, dict) and "<<" in p:
        return "literal"
    return "other"


def matrix() -> Dict[str, Dict[str, Dict[str, Any]]]:
    """{fixture: {reader: {"verdict", "p"}}}."""
    out: Dict[str, Dict[str, Dict[str, Any]]] = {}
    for f, fx in FIXTURES.items():
        res = read_all(fx["doc"])
        out[f] = {r: {"verdict": verdict(v["value"], fx["spec"]),
                      "p": v["value"] if v["value"] == REFUSED else v["value"].get("p")} for r, v in res.items()}
    return out


def alias_sharing() -> Dict[str, Optional[bool]]:
    return {r: v["shared"] for r, v in read_all(ALIAS_DOC).items()}


# --- the service fleet ---------------------------------------------------------------------------------------
DEFAULTS = {"timeout": 30, "retries": 3, "log_level": "info",
            "db": {"host": "db.internal", "port": 5432, "pool": 10, "ssl": True},
            "cache": {"ttl": 300, "size_mb": 64}}


def deep_merge(base: Dict[str, Any], over: Dict[str, Any]) -> Dict[str, Any]:
    out = copy.deepcopy(base)
    for k, v in over.items():
        out[k] = deep_merge(out[k], v) if isinstance(v, dict) and isinstance(out.get(k), dict) else v
    return out


def make_fleet(seed: int = 217, n: int = 300) -> Dict[str, Any]:
    """One config file: a `defaults` anchor and n services that merge it and override a few keys. 40% override
    one key inside `db` or `cache` (the author expects the other nested keys to stay). Returns the text, the
    overrides, and what each author meant (defaults deep-merged with the override)."""
    rng = np.random.default_rng(seed)
    lines = ["defaults: &defaults", "  timeout: 30", "  retries: 3", "  log_level: info",
             "  db: {host: db.internal, port: 5432, pool: 10, ssl: true}", "  cache: {ttl: 300, size_mb: 64}",
             "services:"]
    overrides: Dict[str, Dict[str, Any]] = {}
    for i in range(n):
        name = f"svc-{i:03d}"
        over: Dict[str, Any] = {}
        if rng.random() < 0.6:
            over["timeout"] = int(rng.choice([10, 60, 120]))
        if rng.random() < 0.3:
            over["log_level"] = str(rng.choice(["debug", "warn"]))
        if rng.random() < 0.4:
            if rng.random() < 0.7:
                over["db"] = {"host": f"db-{i % 7}.internal"}
            else:
                over["cache"] = {"ttl": int(rng.choice([60, 900]))}
        body = [f"      {k}: {json.dumps(v).replace(chr(34), '')}" for k, v in over.items()]
        merge = "      <<: *defaults"
        lines += [f"  {name}:"] + (body + [merge] if rng.random() < 0.25 else [merge] + body)
        overrides[name] = over
    intended = {s: deep_merge(DEFAULTS, o) for s, o in overrides.items()}
    return {"text": "\n".join(lines) + "\n", "overrides": overrides, "intended": intended}


def leaves(d: Any, prefix: str = "") -> Dict[str, Any]:
    if not isinstance(d, dict):
        return {prefix: d}
    out: Dict[str, Any] = {}
    for k, v in d.items():
        out.update(leaves(v, f"{prefix}.{k}" if prefix else str(k)))
    return out


def fleet_study(fleet: Dict[str, Any]) -> Dict[str, Dict[str, Any]]:
    """Per reader: services whose config equals the author's intent, and settings (leaf keys) missing or wrong.
    `top_missing` counts services where cfg['timeout'] would raise KeyError (the loud case)."""
    res = read_all(fleet["text"])
    out: Dict[str, Dict[str, Any]] = {}
    nested = {s for s, o in fleet["overrides"].items() if any(isinstance(v, dict) for v in o.values())}
    for r, v in res.items():
        if v["value"] == REFUSED:
            out[r] = {"refused": v.get("error", "error"), "exact": 0, "missing": 0, "wrong": 0, "top_missing": 0,
                      "nested_exact": 0, "flat_exact": 0}
            continue
        svcs = v["value"]["services"]
        exact = missing = wrong = top = n_ex = f_ex = 0
        for s, want in fleet["intended"].items():
            got = svcs.get(s) or {}
            got = {k: g for k, g in got.items() if k != "<<"}
            lw, lg = leaves(want), leaves(got)
            missing += sum(k not in lg for k in lw)
            wrong += sum(k in lg and lg[k] != lw[k] for k in lw)
            top += "timeout" not in got
            ok = lg == lw
            exact += ok
            n_ex += ok and s in nested
            f_ex += ok and s not in nested
        out[r] = {"refused": "", "exact": exact, "missing": missing, "wrong": wrong, "top_missing": top,
                  "nested_exact": n_ex, "flat_exact": f_ex}
    out["_meta"] = {"services": len(fleet["intended"]), "nested": len(nested),
                    "settings": sum(len(leaves(w)) for w in fleet["intended"].values())}
    return out


def fleet_head(fleet: Dict[str, Any], k: int) -> str:
    """The defaults block plus the first k services."""
    return "\n  svc-".join(fleet["text"].split("\n  svc-")[: k + 1]).rstrip("\n") + "\n"


def alias_cap(fleet: Dict[str, Any], reader: str = "yaml parse") -> int:
    """Largest number of services (one `*defaults` alias each) the reader accepts before refusing the file."""
    lo, hi = 0, len(fleet["intended"])
    while lo < hi:
        mid = (lo + hi + 1) // 2
        if read_all(fleet_head(fleet, mid))[reader]["value"] == REFUSED:
            hi = mid - 1
        else:
            lo = mid
    return lo


def nested_anchor_fix(fleet: Dict[str, Any]) -> str:
    """The fix inside YAML: give each nested default its own anchor and merge it at the nested level too."""
    t = fleet["text"].replace("  db: {host: db.internal, port: 5432, pool: 10, ssl: true}",
                              "  db: &db {host: db.internal, port: 5432, pool: 10, ssl: true}")
    t = t.replace("  cache: {ttl: 300, size_mb: 64}", "  cache: &cache {ttl: 300, size_mb: 64}")
    t = t.replace("db: {host: ", "db: {<<: *db, host: ").replace("cache: {ttl: ", "cache: {<<: *cache, ttl: ")
    return t.replace("db: &db {<<: *db, host: ", "db: &db {host: ").replace("cache: &cache {<<: *cache, ttl: ",
                                                                            "cache: &cache {ttl: ")


def check(text: str) -> List[Dict[str, str]]:
    """For the app: one document, what each reader makes of the top-level mapping."""
    rows = []
    for r, v in read_all(text).items():
        val = v["value"]
        rows.append({"reader": r, "result": f"refused ({v.get('error', '')})" if val == REFUSED
                     else json.dumps(val)[:140]})
    return rows
