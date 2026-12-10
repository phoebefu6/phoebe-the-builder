"""The findings the README states, asserted against the engine (real SQLite)."""

from __future__ import annotations

import json
import os

import explore as E
import pytest


@pytest.fixture(scope="module")
def r() -> dict:
    return {k: E.run(226, hz) for k, hz in {"retry": ("retry queue",), "crash": ("consumer crash",),
                                             "replay": ("ops replay",)}.items()}


def test_late_retry_makes_guarded_upsert_leave_zombies(r: dict) -> None:
    a = r["retry"]["appliers"]
    assert a["mirror: LSN-guarded upsert"]["stale"] == 0 and a["mirror: LSN-guarded upsert"]["zombie"] > 0
    assert a["mirror: guarded + tombstones"] == {**a["mirror: guarded + tombstones"], "stale": 0, "zombie": 0,
                                                 "missing": 0}


def test_mirror_guard_reused_on_a_sum_drops_late_money(r: dict) -> None:
    hw = r["retry"]["appliers"]["ledger: LSN high-water mark"]
    assert hw["under"] > 0
    assert r["retry"]["appliers"]["ledger: add every message"]["accounts_wrong"] == 0


def test_crash_redelivery_is_harmless_to_the_mirror_and_double_counts_the_ledger(r: dict) -> None:
    a = r["crash"]["appliers"]
    assert a["mirror: blind upsert"]["stale"] == 0
    assert a["ledger: add every message"]["over"] > 0
    assert a["ledger: add, atomic offsets"]["accounts_wrong"] == 0


def test_atomic_offsets_do_not_fix_an_ops_replay(r: dict) -> None:
    a = r["replay"]["appliers"]
    assert a["ledger: add, atomic offsets"]["over"] == a["ledger: add every message"]["over"] > 0
    assert a["ledger: dedupe ids, keep all"]["accounts_wrong"] == 0


def test_rollback_really_happens() -> None:
    import numpy as np

    ev = E.make_events(np.random.default_rng(1), 50, 600)
    log = [(e, "original") for e in ev]
    atomic = E.consume(log, E.s_naive, "ledger", True, [550])
    plain = E.consume(log, E.s_naive, "ledger", False, [550])
    assert atomic["applied"] == plain["applied"] == 650
    assert sum(atomic["state"].values()) == sum(e["amount"] for e in ev)
    assert sum(plain["state"].values()) != sum(e["amount"] for e in ev)


def test_committed_evidence_numbers() -> None:
    if not os.path.exists("results.json"):
        pytest.skip("evidence not built yet")
    s = json.load(open("results.json"))["seeds"]
    assert max(s["mirror: guarded + tombstones"]["wrong"]) == 0
    assert max(s["ledger: dedupe ids, keep all"]["wrong"]) == 0
    assert min(s["ledger: LSN high-water mark"]["net"]) < 0 and max(s["ledger: LSN high-water mark"]["net"]) < 0
