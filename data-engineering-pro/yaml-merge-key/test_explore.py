"""The findings the README states, asserted against the engine."""

from __future__ import annotations

import explore as E
import pytest


def test_pyyaml_and_ruamel_merge_shallow() -> None:
    for r in ("PyYAML safe_load (C)", "ruamel safe", "omegaconf"):
        p = E.PY_READERS[r](E.FIXTURES["nested override"]["doc"])["p"]
        assert dict(p["db"]) == {"host": "prod"}, r  # port gone: the merge is shallow


def test_yaml_12_loader_keeps_merge_key_literally() -> None:
    p = E.PY_READERS["yamlcore (1.2)"](E.FIXTURES["override after <<"]["doc"])["p"]
    assert "<<" in p and "a" not in p


def test_pyyaml_last_of_two_merge_keys_wins() -> None:
    assert E.PY_READERS["PyYAML SafeLoader"](E.FIXTURES["two << keys"]["doc"])["p"] == {"a": 2, "b": 2}


def test_fleet_merging_readers_miss_every_nested_override() -> None:
    fl = E.make_fleet()
    st = E.fleet_study(fl)
    assert st["_meta"]["nested"] == 108
    assert st["PyYAML safe_load (C)"]["exact"] == 192 and st["PyYAML safe_load (C)"]["nested_exact"] == 0
    assert st["yamlcore (1.2)"]["exact"] == 0
    fixed = E.fleet_study(dict(fl, text=E.nested_anchor_fix(fl)))
    assert fixed["PyYAML safe_load (C)"]["exact"] == 300


@pytest.mark.skipif(not E.node_available(), reason="node + npm ci needed")
def test_js_readers_literal_and_alias_cap() -> None:
    res = E.read_all(E.FIXTURES["override after <<"]["doc"])
    assert "<<" in res["js-yaml load"]["value"]["p"] and "<<" in res["yaml parse"]["value"]["p"]
    assert res["yaml merge:true"]["value"]["p"] == {"a": 1, "b": 9}
    assert E.alias_cap(E.make_fleet()) == 99
