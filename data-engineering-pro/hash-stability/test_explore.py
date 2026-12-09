"""The findings the README states, asserted against live worker processes (only the ones that hold on any build)."""

from __future__ import annotations

import explore as E
import numpy as np
import pytest

C = E.CANON


def key(got, name, batch):
    return got[name][batch][0]


@pytest.fixture(scope="module")
def two():
    b = {"base": [E.FLAT], "set": [E.WITH_SET], "moved": [E.reorder(E.FLAT)], "float": [E.floatify(E.FLAT)],
         "nfd": [E.decompose(E.FLAT)]}
    return E.worker(b, 1), E.worker(b, 2)


def test_builtin_hash_changes_with_the_process(two) -> None:
    a, b = two
    assert key(a, "hash(tuple(values))", "base") != key(b, "hash(tuple(values))", "base")
    assert key(a, "md5(json sort_keys)", "base") == key(b, "md5(json sort_keys)", "base")


def test_sort_keys_fixes_order_and_nothing_else(two) -> None:
    a, _ = two
    n = "md5(json sort_keys)"
    assert key(a, n, "moved") == key(a, n, "base")
    assert key(a, n, "float") != key(a, n, "base") and key(a, n, "nfd") != key(a, n, "base")
    assert key(a, "md5(json.dumps)", "moved") != key(a, "md5(json.dumps)", "base")


def test_canonical_survives_every_change_and_both_processes(two) -> None:
    a, b = two
    assert len({key(x, C, k) for x in (a, b) for k in ("base", "moved", "float", "nfd")}) == 1
    assert key(a, C, "set") == key(b, C, "set") != key(a, C, "base")


def test_canonical_refuses_an_unknown_type() -> None:
    got = E.worker({"x": [{"id": "A", "when": complex(1, 2)}]}, 1, only=[C, "md5(json sort_keys)"])
    assert got[C]["x"].startswith("ERROR TypeError") and isinstance(got["md5(json sort_keys)"]["x"], list)


def test_collisions() -> None:
    got = E.collisions()
    assert got["hash(tuple(values))"]["qty -1 vs qty -2"] == "SAME KEY"
    assert got["md5('|'.join(values))"]["'a|b','c' vs 'a','b|c'"] == "SAME KEY"
    assert got["md5('|'.join(values))"]["note None vs note 'None'"] == "SAME KEY"
    wanted = {label: ("different" if differ else "SAME KEY") for label, _, _, differ in E.PAIRS}
    assert got[C] == wanted


def test_orders_are_seeded_and_fictional() -> None:
    a, b = E.make_orders(np.random.default_rng(7), 50), E.make_orders(np.random.default_rng(7), 50)
    assert a == b and len({r["order_id"] for r in a}) == 50
    assert all(isinstance(r["tags"], frozenset) and isinstance(r["qty"], int) for r in a)


def test_redelivery_small() -> None:
    rows = E.make_orders(np.random.default_rng(7), E.N_REDELIVERED + 200)
    got = E.redelivery(rows, 3, 4)
    assert all(v == 0 for k, v in got[C].items() if k != "distinct keys on day 1")
    assert got["hash(tuple(values))"]["nothing else changed"] == E.N_REDELIVERED
    assert got["md5(json sort_keys)"]["qty arrives as 3.0, not 3"] == E.N_REDELIVERED


@pytest.mark.skipif(E.NODE is None, reason="no node binary")
def test_python_and_node() -> None:
    rows = E.make_orders(np.random.default_rng(7), 300)
    got = E.two_languages(rows)
    assert got["agree"][C] == 300 and got["agree"]["md5(json sort_keys)"] == 0
    assert got["agree"]["md5(json sorted compact utf8)"] == 300 - got["rows with a whole-number amount"]
