"""The findings the README states, asserted against the engine and against the real Day 98 registry."""

from __future__ import annotations

import importlib.util
import json
import os
import sys

import explore as E
import pytest

REG = os.path.join(os.path.dirname(__file__), "..", "..", "data-quality-governance", "schema-registry", "registry.py")


@pytest.fixture(scope="module")
def r() -> dict:
    return E.run(228)


def o(r: dict, c: str, d: str, f: str) -> str:
    return r[c][d][f]["outcome"]


def test_hardcoded_verdicts_are_what_day_98_returns() -> None:
    if not os.path.exists(REG):
        pytest.skip("Day 98 registry not checked out")
    spec = importlib.util.spec_from_file_location("reg98", REG)
    R = importlib.util.module_from_spec(spec)
    sys.modules["reg98"] = R
    spec.loader.exec_module(R)

    def S(s: list, v: int):  # noqa: ANN202
        return R.Schema("orders", v, [R.Field(f["name"], f["type"], f["null"], f["default"] == E.NODEF) for f in s])

    for name, (make, said) in E.CHANGES.items():
        ch = R.compare(S(E.V1, 1), S(make(E.V1), 2))["changes"]
        assert (any(c.breaks_backward for c in ch), any(c.breaks_forward for c in ch)) == said, name


def test_registry_has_add_and_remove_directions_swapped(r: dict) -> None:
    assert r["add required field"]["registry"] == {"backward": "safe", "forward": "break"}
    assert all(o(r, "add required field", "forward", f) == "EXACT" for f in E.FORMATS)
    assert all(o(r, "add required field", "backward", f) != "EXACT" for f in E.FORMATS)
    assert all(o(r, "remove field", "backward", f) == "EXACT" for f in E.FORMATS)
    assert all(o(r, "remove field", "forward", f) != "EXACT" for f in E.FORMATS)


def test_avro_is_never_silent_parquet_and_protobuf_are(r: dict) -> None:
    for c in r:
        for d in ("backward", "forward"):
            assert o(r, c, d, "avro") != "SILENT"
    assert o(r, "add field with default", "backward", "parquet") == "SILENT"  # missing column -> null, not 'web'
    assert o(r, "add field with default", "backward", "protobuf") == "SILENT"  # proto3 has no custom default


def test_protobuf_rename_is_free_and_wire_type_change_reads_zero(r: dict) -> None:
    assert o(r, "rename field", "backward", "protobuf") == "EXACT"
    assert r["widen float -> double"]["backward"]["protobuf"]["wrong"] == 1000
    assert r["narrow long -> int"]["backward"]["protobuf"]["wrong"] == 109  # truncated, no error


def test_alias_only_works_reader_side(r: dict) -> None:
    assert o(r, "rename field + alias", "backward", "avro") == "EXACT"
    assert o(r, "rename field + alias", "forward", "avro") == "NEEDLESS"


def test_pydantic_coerces_one_way_only(r: dict) -> None:
    assert o(r, "int -> string", "forward", "json") == "EXACT"  # "3" -> int accepted
    assert o(r, "int -> string", "backward", "json") == "NEEDLESS"  # 3 -> str refused


def test_evidence_file_matches_engine() -> None:
    if not os.path.exists("results.json"):
        pytest.skip("evidence not built")
    t = json.load(open("results.json"))["tally"]
    assert t == {"cells": 96, "safe_but_silent": 12, "safe_but_refused": 8, "break_but_exact": 25, "agree": 51}
