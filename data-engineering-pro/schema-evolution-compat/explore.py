"""One schema change at a time through four real readers, scored against what each reader SHOULD have returned.

The Day 98 registry gives a verdict from rules. This build applies the same twelve changes to real serialised data
- Avro (fastavro schema resolution), Parquet (pyarrow dataset read with the consumer's schema), JSON (a pydantic v2
consumer model) and Protobuf (proto3 wire format, dynamic messages) - in both directions:
  backward = a consumer on the NEW schema reads data written with the OLD one
  forward  = a consumer on the OLD schema reads data written with the NEW one
Every record has an intended value (the writer's value converted to the reader's declared type, the reader's
default when the writer never had the field, or REFUSE when the reader's contract cannot hold it). Each read is then
EXACT, REFUSED (correctly), NEEDLESS (refused data it could have read) or SILENT (no error, rows wrong).
Seeded (Generator(228), seeds 1-30), every value fictional.
"""

from __future__ import annotations

import io
import json
import os
import tempfile
from typing import Any, Callable, Dict, List, Optional, Tuple

os.environ.setdefault("PROTOCOL_BUFFERS_PYTHON_IMPLEMENTATION", "python")  # dynamic messages need the pure backend

import fastavro
import numpy as np
import pyarrow as pa
import pyarrow.dataset as pds
import pyarrow.parquet as pq
import pydantic
from google.protobuf import descriptor_pb2, descriptor_pool, message_factory

NODEF = "<no default>"
REFUSE = "<refuse>"
INT32 = (-(2**31), 2**31 - 1)
FORMATS = ("avro", "parquet", "json", "protobuf")


def fld(name: str, typ: str, lid: int, null: bool = False, default: Any = NODEF, aliases: Tuple[str, ...] = ()) -> Dict[str, Any]:
    """lid = logical id: same lid means same meaning (and the same protobuf field number)."""
    return {"name": name, "type": typ, "lid": lid, "null": null, "default": default, "aliases": aliases}


V1 = [fld("order_id", "long", 1), fld("qty", "int", 2), fld("price", "float", 3),
      fld("coupon", "string", 4, null=True, default=None), fld("note", "string", 5)]


def _swap(target: str, **kw: Any) -> Callable[[List[Dict[str, Any]]], List[Dict[str, Any]]]:
    return lambda s: [dict(f, **kw) if f["name"] == target else f for f in s]


# change name -> (v2 from v1, Day 98 registry verdict as (breaks_backward, breaks_forward)).
# The verdicts are what data-quality-governance/schema-registry/registry.py returns; test_explore.py re-runs it.
CHANGES: Dict[str, Tuple[Callable[[List[Dict[str, Any]]], List[Dict[str, Any]]], Tuple[bool, bool]]] = {
    "add field with default": (lambda s: s + [fld("channel", "string", 6, default="web")], (False, False)),
    "add required field": (lambda s: s + [fld("region", "string", 6)], (False, True)),
    "remove field": (lambda s: [f for f in s if f["name"] != "note"], (True, False)),
    "rename field": (_swap("qty", name="quantity"), (True, True)),
    "rename field + alias": (_swap("qty", name="quantity", aliases=("qty",)), (True, True)),
    "widen int -> long": (_swap("qty", type="long"), (False, False)),
    "narrow long -> int": (_swap("order_id", type="int"), (True, True)),
    "widen float -> double": (_swap("price", type="double"), (False, False)),
    "int -> string": (_swap("qty", type="string"), (True, True)),
    "nullable -> required": (_swap("coupon", null=False, default=NODEF), (True, True)),
    "required -> nullable": (_swap("note", null=True, default=None), (False, False)),
    "reorder fields": (lambda s: s[::-1], (False, False)),
}


def make_rows(schema: List[Dict[str, Any]], n: int, rng: np.random.Generator) -> List[Dict[str, Any]]:
    """Data a producer on `schema` writes. Values respect the writer's own types."""
    cols: Dict[str, List[Any]] = {}
    big = rng.random(n) < 0.10
    for f in schema:
        lid, t = f["lid"], f["type"]
        if lid == 1:
            hi = INT32[1] if t == "int" else 2**40
            v = np.where(big & (t == "long"), rng.integers(2**31, hi + 1 if t == "long" else 2**31 + 1, n),
                         rng.integers(1, INT32[1], n))
            cols[f["name"]] = [int(x) for x in v]
        elif lid == 2:
            q = rng.integers(1, 21, n)
            cols[f["name"]] = [str(int(x)) if t == "string" else int(x) for x in q]
        elif lid == 3:
            p = np.round(rng.uniform(1, 500, n), 2)
            cols[f["name"]] = [float(np.float32(x)) if t == "float" else float(x) for x in p]
        elif lid == 4:
            c = rng.integers(1000, 9999, n)
            nul = (rng.random(n) < 0.70) if f["null"] else np.zeros(n, bool)
            cols[f["name"]] = [None if z else f"SAVE{int(x)}" for z, x in zip(nul, c)]
        elif lid == 5:
            nul = (rng.random(n) < 0.20) if f["null"] else np.zeros(n, bool)
            words = np.array(["leave at door", "ring twice", "gift", "no cutlery", "fragile"])
            cols[f["name"]] = [None if z else str(w) for z, w in zip(nul, rng.choice(words, n))]
        elif lid == 6:
            cols[f["name"]] = [str(x) for x in rng.choice(["web", "app", "store"] if f["name"] == "channel"
                                                          else ["north", "south", "east"], n)]
    return [{k: cols[k][i] for k in cols} for i in range(n)]


def _convert(v: Any, wt: str, rt: str) -> Any:
    """Writer value -> the reader's declared type, or REFUSE when the reader's contract cannot hold it."""
    if v is None:
        return None
    if rt in ("int", "long"):
        if wt == "string":
            v = int(v)
        lo, hi = INT32 if rt == "int" else (-(2**63), 2**63 - 1)
        return v if lo <= v <= hi else REFUSE
    if rt == "float":
        return v if float(np.float32(v)) == v else REFUSE
    if rt == "string":
        return str(v)
    return float(v)


def intended(row: Dict[str, Any], writer: List[Dict[str, Any]], reader: List[Dict[str, Any]]) -> Any:
    wby = {f["lid"]: f for f in writer}
    out: Dict[str, Any] = {}
    for f in reader:
        w = wby.get(f["lid"])
        if w is None:
            if f["default"] == NODEF:
                return REFUSE
            v = f["default"]
        else:
            v = _convert(row[w["name"]], w["type"], f["type"])
        if v is REFUSE or (v is None and not f["null"]):
            return REFUSE
        out[f["name"]] = v
    return out


# ---- the four real readers. Each takes (rows, writer schema, reader schema) and returns rows or raises. ----

def _avro(s: List[Dict[str, Any]]) -> Dict[str, Any]:
    fields = []
    for f in s:
        d: Dict[str, Any] = {"name": f["name"], "type": ["null", f["type"]] if f["null"] else f["type"]}
        if f["default"] != NODEF:
            d["default"] = f["default"]
        if f["aliases"]:
            d["aliases"] = list(f["aliases"])
        fields.append(d)
    return {"type": "record", "name": "Order", "fields": fields}


def read_avro(rows: List[Dict[str, Any]], w: List[Dict[str, Any]], r: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    ws, rs = fastavro.parse_schema(_avro(w)), fastavro.parse_schema(_avro(r))
    buf = io.BytesIO()
    fastavro.writer(buf, ws, rows)
    buf.seek(0)
    return list(fastavro.reader(buf, reader_schema=rs))


_ARROW = {"int": pa.int32(), "long": pa.int64(), "float": pa.float32(), "double": pa.float64(), "string": pa.string()}


def read_parquet(rows: List[Dict[str, Any]], w: List[Dict[str, Any]], r: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    wsch = pa.schema([pa.field(f["name"], _ARROW[f["type"]], nullable=f["null"]) for f in w])
    rsch = pa.schema([pa.field(f["name"], _ARROW[f["type"]], nullable=f["null"]) for f in r])
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, "orders.parquet")
        pq.write_table(pa.Table.from_pylist(rows, schema=wsch), p)
        return pds.dataset(p, schema=rsch).to_table().to_pylist()


_PY = {"int": int, "long": int, "float": float, "double": float, "string": str}


def read_json(rows: List[Dict[str, Any]], w: List[Dict[str, Any]], r: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    spec: Dict[str, Any] = {}
    for f in r:
        t = Optional[_PY[f["type"]]] if f["null"] else _PY[f["type"]]
        alias = pydantic.AliasChoices(f["name"], *f["aliases"]) if f["aliases"] else None
        default = ... if f["default"] == NODEF else f["default"]
        spec[f["name"]] = (t, pydantic.Field(default, validation_alias=alias))
    model = pydantic.create_model("Order", **spec)
    return [model.model_validate(json.loads(json.dumps(x))).model_dump() for x in rows]


_PB = descriptor_pb2.FieldDescriptorProto
_PBT = {"int": _PB.TYPE_INT32, "long": _PB.TYPE_INT64, "float": _PB.TYPE_FLOAT, "double": _PB.TYPE_DOUBLE,
        "string": _PB.TYPE_STRING}


def _pb_class(s: List[Dict[str, Any]]) -> Any:
    """A private descriptor pool per schema: the global pool would hand back a stale class after a module reload."""
    pkg = "orders"
    fdp = descriptor_pb2.FileDescriptorProto(name=pkg + ".proto", package=pkg, syntax="proto3")
    m = fdp.message_type.add(name="Order")
    for f in s:  # proto3 has no required and no custom defaults; nullable = `optional` (presence tracked)
        x = m.field.add(name=f["name"], number=f["lid"], type=_PBT[f["type"]], label=_PB.LABEL_OPTIONAL)
        if f["null"]:
            x.proto3_optional, x.oneof_index = True, len(m.oneof_decl)
            m.oneof_decl.add(name="_" + f["name"])
    return message_factory.GetMessages([fdp], pool=descriptor_pool.DescriptorPool())[pkg + ".Order"]


def read_protobuf(rows: List[Dict[str, Any]], w: List[Dict[str, Any]], r: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    W, R = _pb_class(w), _pb_class(r)
    out = []
    for x in rows:
        m = R.FromString(W(**{k: v for k, v in x.items() if v is not None}).SerializeToString())
        out.append({f["name"]: (None if f["null"] and not m.HasField(f["name"]) else getattr(m, f["name"]))
                    for f in r})
    return out


READERS = {"avro": read_avro, "parquet": read_parquet, "json": read_json, "protobuf": read_protobuf}


def score(rows: List[Dict[str, Any]], w: List[Dict[str, Any]], r: List[Dict[str, Any]], fmt: str) -> Dict[str, Any]:
    want = [intended(x, w, r) for x in rows]
    must_refuse = sum(1 for x in want if x is REFUSE)
    try:
        got = READERS[fmt](rows, w, r)
    except Exception as e:  # noqa: BLE001 - any exception is the reader refusing the batch
        if "No message class registered" in str(e):  # a broken protobuf install, not the reader refusing
            raise RuntimeError("protobuf backend cannot build dynamic messages: set "
                               "PROTOCOL_BUFFERS_PYTHON_IMPLEMENTATION=python before anything imports protobuf") from e
        return {"outcome": "REFUSED" if must_refuse else "NEEDLESS", "wrong": 0, "must_refuse": must_refuse,
                "error": type(e).__name__}
    wrong = sum(1 for a, b in zip(got, want) if b is REFUSE or a != b)
    return {"outcome": "SILENT" if wrong else "EXACT", "wrong": wrong, "must_refuse": must_refuse, "error": ""}


def run(seed: int = 228, n: int = 1000, changes: Optional[List[str]] = None) -> Dict[str, Any]:
    out: Dict[str, Any] = {}
    for name in changes or list(CHANGES):
        make, (bb, bf) = CHANGES[name]
        v2 = make(V1)
        rng = np.random.default_rng([seed, list(CHANGES).index(name)])
        old_rows, new_rows = make_rows(V1, n, rng), make_rows(v2, n, rng)
        out[name] = {"registry": {"backward": "break" if bb else "safe", "forward": "break" if bf else "safe"},
                     "backward": {f: score(old_rows, V1, v2, f) for f in FORMATS},
                     "forward": {f: score(new_rows, v2, V1, f) for f in FORMATS}}
    return out


def tally(res: Dict[str, Any]) -> Dict[str, int]:
    """Registry verdict vs real readers, per (change, direction, format) cell."""
    t = {"cells": 0, "safe_but_silent": 0, "safe_but_refused": 0, "break_but_exact": 0, "agree": 0}
    for c in res.values():
        for d in ("backward", "forward"):
            for f in FORMATS:
                o, said = c[d][f]["outcome"], c["registry"][d]
                t["cells"] += 1
                if said == "safe" and o == "SILENT":
                    t["safe_but_silent"] += 1
                elif said == "safe" and o in ("REFUSED", "NEEDLESS"):
                    t["safe_but_refused"] += 1
                elif said == "break" and o == "EXACT":
                    t["break_but_exact"] += 1
                else:
                    t["agree"] += 1
    return t


if __name__ == "__main__":
    r = run()
    for name, c in r.items():
        for d in ("backward", "forward"):
            cells = "  ".join(f"{f}:{c[d][f]['outcome']}({c[d][f]['wrong']})" for f in FORMATS)
            print(f"{name:24s} {d:8s} registry={c['registry'][d]:5s} {cells}")
    print(tally(r))
