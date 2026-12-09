"""Which row-hash recipes give the same dedupe key for the same record in a new process, a new column order,
a float where an int was, a decomposed accent, and a second language?

Every key is computed in a WORKER process started with a fixed PYTHONHASHSEED, never in the calling process,
so the numbers are reproducible. The recipes live in a source string so the same text runs in the worker,
in the Streamlit app and inside the notebook.
"""

from __future__ import annotations

import base64
import json
import os
import pickle
import shutil
import subprocess
import sys
import unicodedata
from typing import Any, Callable, Dict, List, Optional, Tuple

import numpy as np

Row = Dict[str, Any]
NODE: Optional[str] = shutil.which("node")
CANON = "typed canonical sha256"

RECIPES_SRC = r'''
import hashlib, json, struct, unicodedata

def md5(s):
    return hashlib.md5(s.encode("utf-8")).hexdigest()

def canon(v):
    """Typed, length-prefixed bytes. Choices: 3 == 3.0, NFC == NFD, a set is its sorted members. Refuses unknown types."""
    if v is None:
        return b"n"
    if isinstance(v, bool):
        return b"t" if v else b"f"
    if isinstance(v, int):
        return b"i" + str(v).encode()
    if isinstance(v, float):
        if v == v and abs(v) != float("inf") and v == int(v):
            return b"i" + str(int(v)).encode()
        return b"d" + struct.pack(">d", v).hex().encode()
    if isinstance(v, str):
        b = unicodedata.normalize("NFC", v).encode("utf-8")
        return b"s%d:" % len(b) + b
    if isinstance(v, (set, frozenset)):
        return canon(sorted(canon(x) for x in v))
    if isinstance(v, bytes):
        return b"b%d:" % len(v) + v
    if isinstance(v, (list, tuple)):
        return b"l%d:" % len(v) + b"".join(canon(x) for x in v)
    if isinstance(v, dict):
        return b"m%d:" % len(v) + b"".join(canon(k) + canon(v[k]) for k in sorted(v))
    raise TypeError("canonical recipe refuses " + type(v).__name__)

def each(fn):
    return lambda rows: [str(fn(r)) for r in rows]

def pandas_rows(rows):
    import pandas as pd
    return [str(x) for x in pd.util.hash_pandas_object(pd.DataFrame(rows), index=False)]

def polars_rows(rows):
    import polars as pl
    return [str(x) for x in pl.DataFrame(rows).hash_rows(seed=0)]

RECIPES = [
    ("hash(tuple(values))", "Python's built-in hash of the values", each(lambda r: hash(tuple(r.values())))),
    ("hash(frozenset(items))", "built-in hash, order-free", each(lambda r: hash(frozenset(r.items())))),
    ("md5(str(row))", "md5 of the dict's printed form", each(lambda r: md5(str(r)))),
    ("md5('|'.join(values))", "md5 of the values joined with a pipe", each(lambda r: md5("|".join(str(v) for v in r.values())))),
    ("md5(json.dumps)", "json.dumps(row, default=str)", each(lambda r: md5(json.dumps(r, default=str)))),
    ("md5(json sort_keys)", "json.dumps(row, sort_keys=True, default=str), the pasted recipe",
     each(lambda r: md5(json.dumps(r, sort_keys=True, default=str)))),
    ("md5(json sorted compact utf8)", "sort_keys, separators=(',', ':'), ensure_ascii=False, default=str",
     each(lambda r: md5(json.dumps(r, sort_keys=True, separators=(",", ":"), ensure_ascii=False, default=str)))),
    ("pandas hash_pandas_object", "pd.util.hash_pandas_object(frame, index=False)", pandas_rows),
    ("polars hash_rows", "pl.DataFrame(rows).hash_rows(seed=0)", polars_rows),
    ("typed canonical sha256", "sorted keys, type tags, NFC, integral floats as ints, sets sorted",
     each(lambda r: hashlib.sha256(canon(r)).hexdigest())),
]

def run_all(batches, only=None):
    out = {}
    for name, _, fn in RECIPES:
        if only and name not in only:
            continue
        out[name] = {}
        for label, rows in batches.items():
            try:
                out[name][label] = fn(rows)
            except Exception as e:
                out[name][label] = "ERROR " + type(e).__name__ + ": " + str(e).splitlines()[0][:80]
    return out
'''

WORKER_MAIN = r'''
import base64, pickle, sys, json, warnings
warnings.simplefilter("ignore")
job = pickle.loads(base64.b64decode(sys.stdin.read()))
def build(v):  # a set is filled HERE, in the order given, so its layout never depends on the calling process
    return frozenset(v[1]) if isinstance(v, tuple) and v[:1] == ("__set__",) else v
job["batches"] = {k: [{f: build(v) for f, v in r.items()} for r in rows] for k, rows in job["batches"].items()}
print(json.dumps(run_all(job["batches"], job.get("only"))))
'''

NODE_SRC = r'''
const crypto = require("crypto");
const md5 = s => crypto.createHash("md5").update(s, "utf8").digest("hex");
const sorted = r => JSON.stringify(r, Object.keys(r).sort());
function canon(v) {
  if (v === null || v === undefined) return Buffer.from("n");
  if (typeof v === "boolean") return Buffer.from(v ? "t" : "f");
  if (typeof v === "number") {
    if (Number.isInteger(v)) return Buffer.from("i" + BigInt(v).toString());
    const b = Buffer.alloc(8); b.writeDoubleBE(v); return Buffer.from("d" + b.toString("hex"));
  }
  if (typeof v === "string") { const b = Buffer.from(v.normalize("NFC"), "utf8"); return Buffer.concat([Buffer.from("s" + b.length + ":"), b]); }
  if (Array.isArray(v)) return Buffer.concat([Buffer.from("l" + v.length + ":"), ...v.map(canon)]);
  const ks = Object.keys(v).sort();
  return Buffer.concat([Buffer.from("m" + ks.length + ":"), ...ks.map(k => Buffer.concat([canon(k), canon(v[k])]))]);
}
const R = {
  "md5('|'.join(values))": r => md5(Object.values(r).join("|")),
  "md5(json.dumps)": r => md5(JSON.stringify(r)),
  "md5(json sort_keys)": r => md5(sorted(r)),
  "md5(json sorted compact utf8)": r => md5(sorted(r)),
  "typed canonical sha256": r => crypto.createHash("sha256").update(canon(r)).digest("hex"),
};
const job = JSON.parse(require("fs").readFileSync(0, "utf8"));
const out = {};
for (const k of Object.keys(R)) out[k] = job.rows.map(R[k]);
out["__numbers__"] = job.numbers.map(x => JSON.stringify(x));
console.log(JSON.stringify(out));
'''
NODE_EQUIVALENT = {
    "md5('|'.join(values))": "Object.values(row).join('|')",
    "md5(json.dumps)": "JSON.stringify(row)",
    "md5(json sort_keys)": "JSON.stringify(row, sortedKeys)",
    "md5(json sorted compact utf8)": "JSON.stringify(row, sortedKeys)",
    CANON: "the same byte spec, written in JavaScript",
}

_ns: Dict[str, Any] = {}
exec(RECIPES_SRC, _ns)  # noqa: S102 - our own source, so the app can also run a recipe in-process
RECIPE_NOTES: Dict[str, str] = {name: note for name, note, _ in _ns["RECIPES"]}
NAMES: List[str] = list(RECIPE_NOTES)


def worker(batches: Dict[str, List[Row]], hashseed: int, only: Optional[List[str]] = None) -> Dict[str, Dict[str, Any]]:
    """Keys for every recipe and batch, computed in a fresh interpreter with PYTHONHASHSEED=hashseed.

    Sets travel as a sorted list and are rebuilt inside the worker; ("__set__", [...]) fixes the fill order by hand.
    """
    sent = {k: [{f: ("__set__", sorted(v)) if isinstance(v, (set, frozenset)) else v for f, v in r.items()} for r in rows]
            for k, rows in batches.items()}
    job = base64.b64encode(pickle.dumps({"batches": sent, "only": only})).decode()
    env = dict(os.environ, PYTHONHASHSEED=str(hashseed))
    p = subprocess.run([sys.executable, "-c", RECIPES_SRC + WORKER_MAIN], input=job, capture_output=True, text=True, env=env)
    if p.returncode != 0:
        raise RuntimeError(p.stderr[-600:])
    return json.loads(p.stdout.strip().splitlines()[-1])


def node_worker(rows: List[Row], numbers: List[float]) -> Optional[Dict[str, List[str]]]:
    if not NODE:
        return None
    p = subprocess.run([NODE, "-e", NODE_SRC], input=json.dumps({"rows": rows, "numbers": numbers}),
                       capture_output=True, text=True)
    if p.returncode != 0:
        raise RuntimeError(p.stderr[-600:])
    return json.loads(p.stdout)


# ---- the things that change between two runs -------------------------------------------------------------
def reorder(r: Row) -> Row:
    return {k: r[k] for k in reversed(list(r))}


def floatify(r: Row) -> Row:
    return {k: (float(v) if k == "qty" else v) for k, v in r.items()}


def decompose(r: Row) -> Row:
    return {k: (unicodedata.normalize("NFD", v) if isinstance(v, str) else v) for k, v in r.items()}


CHANGES: List[Tuple[str, Callable[[Row], Row]]] = [
    ("columns arrive in another order", reorder),
    ("qty arrives as 3.0, not 3", floatify),
    ("accents arrive decomposed (NFD)", decompose),
]
FLAT: Row = {"order_id": "A-1001", "customer": "Zoë Brandt", "qty": 3, "amount": 59.97, "note": None}
WITH_SET: Row = dict(FLAT, tags=frozenset({"gift", "priority", "fragile"}))
PROBE_SEEDS = list(range(1, 21))


def probe() -> Dict[str, Dict[str, str]]:
    """One record. New process: distinct keys over 20 hash seeds. Each change: same process, changed input."""
    # The reversed-fill column is last but one: an equal set, built in the other order, inside each of the 20 processes.
    backwards = dict(FLAT, tags=("__set__", sorted(WITH_SET["tags"], reverse=True)))
    runs = [worker({"flat": [FLAT], "set": [WITH_SET], "backwards": [backwards]}, s) for s in PROBE_SEEDS]
    batches = {"base": [FLAT]}
    batches.update({label: [fn(FLAT)] for label, fn in CHANGES})
    one = worker(batches, 1)
    out: Dict[str, Dict[str, str]] = {}
    for name in NAMES:
        row: Dict[str, str] = {}
        for label, key in (("new process", "flat"), ("new process, row holds a set", "set")):
            got = [r[name][key] for r in runs]
            row[label] = got[0][:60] if isinstance(got[0], str) else (
                "same key" if len({g[0] for g in got}) == 1 else f"{len({g[0] for g in got})} keys in {len(got)} processes")
        pairs = [(r[name]["set"], r[name]["backwards"]) for r in runs]
        row["same process, the set was filled in reverse"] = "error" if isinstance(pairs[0][0], str) else (
            f"changed in {sum(a != b for a, b in pairs)} of {len(pairs)} processes")
        base = one[name]["base"]
        for label, _ in CHANGES:
            got = one[name][label]
            err = got if isinstance(got, str) else (base if isinstance(base, str) else None)
            row[label] = err[:60] if err else ("same key" if got == base else "KEY CHANGED")
        out[name] = row
    return out


PAIRS: List[Tuple[str, Row, Row, bool]] = [  # label, a, b, should the keys differ?
    ("qty -1 vs qty -2", {"id": "A", "qty": -1}, {"id": "A", "qty": -2}, True),
    ("'a|b','c' vs 'a','b|c'", {"x": "a|b", "y": "c"}, {"x": "a", "y": "b|c"}, True),
    ("note None vs note 'None'", {"id": "A", "note": None}, {"id": "A", "note": "None"}, True),
    ("qty 1 vs qty '1'", {"id": "A", "qty": 1}, {"id": "A", "qty": "1"}, True),
    ("flag 1 vs flag True", {"id": "A", "flag": 1}, {"id": "A", "flag": True}, True),
    ("0.1 + 0.2 vs 0.3", {"id": "A", "amount": 0.1 + 0.2}, {"id": "A", "amount": 0.3}, True),
    ("qty 1 vs qty 1.0 (a choice)", {"id": "A", "qty": 1}, {"id": "A", "qty": 1.0}, False),
]


def collisions() -> Dict[str, Dict[str, str]]:
    batches = {}
    for label, a, b, _ in PAIRS:
        batches[label + "#a"], batches[label + "#b"] = [a], [b]
    got = worker(batches, 1)
    out: Dict[str, Dict[str, str]] = {}
    for name in NAMES:
        out[name] = {}
        for label, _, _, _ in PAIRS:
            a, b = got[name][label + "#a"], got[name][label + "#b"]
            out[name][label] = "error" if isinstance(a, str) or isinstance(b, str) else ("SAME KEY" if a == b else "different")
    return out


# ---- a fictional order feed ------------------------------------------------------------------------------
FIRST = ["Anna", "Ben", "Chloé", "Dmitri", "Elif", "Farid", "Grégoire", "Hana", "Ivo", "Jürgen", "Kemal",
         "Lena", "Matías", "Nora", "Omar", "Petra", "Quinn", "Renée", "Sven", "Tara"]
LAST = ["Adler", "Brandt", "Castel", "Dvořák", "Engel", "Fischer", "García", "Holm", "Ivers", "Jansen",
        "Kovač", "Lund", "Meyer", "Nagy", "Olsen", "Pohl"]
PRICES = [4.0, 5.5, 9.99, 12.0, 14.5, 19.99, 25.0, 39.95]
TAGS = ["gift", "priority", "fragile", "backorder", "wholesale", "sample"]
NOTES = [None, None, None, "leave at door", "call first", "invoice by email"]
N_DAY1, N_REDELIVERED = 3000, 1000


def make_orders(rng: np.random.Generator, n: int = N_DAY1) -> List[Row]:
    rows: List[Row] = []
    for i in range(n):
        qty = int(rng.integers(1, 6))
        k = int(rng.choice([0, 0, 1, 2, 3]))
        rows.append({"order_id": f"A-{100000 + i}", "customer": f"{rng.choice(FIRST)} {rng.choice(LAST)}", "qty": qty,
                     "amount": round(qty * float(rng.choice(PRICES)), 2), "note": NOTES[int(rng.integers(len(NOTES)))],
                     "tags": frozenset(str(t) for t in rng.choice(TAGS, size=k, replace=False))})
    return rows


SCENARIOS: List[Tuple[str, Callable[[Row], Row]]] = [("nothing else changed", lambda r: r)] + CHANGES


def redelivery(rows: List[Row], seed_a: int, seed_b: int) -> Dict[str, Dict[str, Any]]:
    """Day 1 loads every row in process A. Day 2, process B is sent the last 1,000 again. How many get a new key?"""
    again = rows[-N_REDELIVERED:]
    day1 = worker({"all": rows}, seed_a)
    day2 = worker({label: [fn(r) for r in again] for label, fn in SCENARIOS}, seed_b)
    out: Dict[str, Dict[str, Any]] = {}
    for name in NAMES:
        seen = day1[name]["all"]
        out[name] = {"distinct keys on day 1": "error" if isinstance(seen, str) else len(set(seen))}
        for label, _ in SCENARIOS:
            got = day2[name][label]
            out[name][label] = "error" if isinstance(seen, str) or isinstance(got, str) else sum(k not in set(seen) for k in got)
    return out


def as_json_rows(rows: List[Row]) -> List[Row]:
    """The same orders as both languages would read them from one JSON file: a set becomes a sorted list."""
    return json.loads(json.dumps([dict(r, tags=sorted(r["tags"])) for r in rows]))


NUMBERS = [12.0, 0.1, 1e-07, 1e16, 1e21, 1e22, 123456789012345680.0]


def two_languages(rows: List[Row]) -> Optional[Dict[str, Any]]:
    """Same JSON rows, the same recipe written in Python and in Node. On how many rows do the keys agree?"""
    js = as_json_rows(rows)
    node = node_worker(js, NUMBERS)
    if node is None:
        return None
    py = worker({"all": js}, 1, only=list(NODE_EQUIVALENT))
    agree = {name: sum(a == b for a, b in zip(py[name]["all"], node[name])) for name in NODE_EQUIVALENT}
    non_ascii = sum(any(ord(c) > 127 for c in r["customer"]) for r in js)
    whole = sum(float(r["amount"]).is_integer() for r in js)
    return {"rows": len(js), "agree": agree, "rows with a non-ASCII name": non_ascii, "rows with a whole-number amount": whole,
            "rows with a null note": sum(r["note"] is None for r in js), "rows with tags": sum(bool(r["tags"]) for r in js),
            "numbers": [[repr(x), json.dumps(x), n] for x, n in zip(NUMBERS, node["__numbers__"])]}
