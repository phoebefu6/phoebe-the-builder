"""The bill against a second, slower implementation written one object-group at a time, then the README's findings."""

from __future__ import annotations

from typing import Any, Dict

import evidence as V
import explore as E
import numpy as np
import pytest


def slow_bill(ds: Dict[str, Any], policy: E.Policy, reads: np.ndarray) -> float:
    """Follows each daily partition through its own life. Shares the price table with the engine and no arithmetic."""
    kb = 1 / 1048576
    n, total = ds["gb"] / ds["size"], 0.0
    for c, born in enumerate(range(-E.BACKLOG, len(reads))):
        here, entered, last, copy_ends = "Standard", born, born, -1
        for day in range(max(0, born), len(reads)):
            age = day - born
            gone = age >= ds["keep"]  # some backlog was already deleted before the rule was switched on
            goal = here
            for at, to in policy:
                if age >= at:
                    goal = to
            if gone or goal != here:
                if here not in ("Standard", "INT"):
                    k = E.CLASSES[here]
                    unused = max(0, k["min_days"] - (day - entered)) * 12 / 365
                    gb = max(ds["size"], k["floor_kb"] * kb) + k["meta_kb"][0] * kb
                    total += n * unused * (gb * k["storage"] + k["meta_kb"][1] * kb * 0.023)
                if gone:
                    break
                if goal == "INT":
                    total += 0 if age == 0 else n * 10e-6
                else:
                    total += n * E.CLASSES[goal]["move"]
                here, entered, last = goal, day, day
            hits = int(reads[day, c])
            if here == "INT":
                last = day if hits else last
                idle = day - last
                rate = 0.004 if idle >= 90 else 0.0125 if idle >= 30 else 0.023
                total += (ds["gb"] * rate + n * 2.5e-6) * 12 / 365 + hits * n * 0.4e-6
                continue
            k = E.CLASSES[here]
            gb = max(ds["size"], k["floor_kb"] * kb) + k["meta_kb"][0] * kb
            total += n * (gb * k["storage"] + k["meta_kb"][1] * kb * 0.023) * 12 / 365 + hits * n * k["get"]
            if k["restore"] is None:
                total += hits * ds["gb"] * ds["part"] * k["read"]
            elif hits and day > copy_ends:
                total += n * k["restore"] + ds["gb"] * (k["read"] + 0.023 * 7 * 12 / 365)
                copy_ends = day + 6
    return total


@pytest.mark.parametrize("name", list(E.DATASETS))
def test_engine_matches_the_slow_bill(name: str) -> None:
    ds = E.DATASETS[name]
    reads = E.reads_for(ds, np.random.default_rng(7), shock=200)
    for p, pol in E.POLICIES.items():
        if p == "Intelligent-Tiering" and ds["size"] < 128 * E.KB:
            continue  # the never-watched rule has its own test
        assert E.bill(ds, pol, reads, size_filter=False)["total"] == pytest.approx(slow_bill(ds, pol, reads), rel=1e-9), p


def test_one_object_by_hand() -> None:
    """1 GB kept 35 days, one object, IA at 30: 5 days used and 25 unused days billed, so 30 days of IA in all."""
    ds = dict(gb=1.0, size=1.0, keep=35, part=1.0, reads=None)
    reads = np.zeros((E.YEAR, E.BACKLOG + E.YEAR), dtype=int)
    u = E.bill(ds, [(30, "IA")], reads)["usd"]
    left = E.YEAR  # partitions deleted during the year, one a day, each having crossed day 30
    assert u["early delete"] == pytest.approx(sum(30 - min(5, d) for d in range(left) if d > 0) * 0.0125 / E.MONTH)


def test_small_objects_are_skipped_by_default_and_never_watched() -> None:
    ds = {**E.DATASETS[V.LOGS]}
    reads = np.zeros((E.YEAR, E.BACKLOG + E.YEAR), dtype=int)
    std = E.bill(ds, [], reads)["total"]
    assert E.bill(ds, E.POLICIES[V.TEXT], reads)["total"] == std
    u = E.bill(ds, E.POLICIES["Intelligent-Tiering"], reads, size_filter=False)["usd"]
    assert u["watching"] == 0 and u["storage"] == pytest.approx(std) and u["moving"] > 0


def test_break_even_lines() -> None:
    assert E.payback_months("IA", 20 * E.KB) is None
    for c in list(E.CLASSES)[1:]:
        assert E.payback_months(c, E.smallest_size_kb(c) * E.KB) == pytest.approx(12, rel=1e-3)
    assert E.reads_to_lose("IA") == pytest.approx((0.023 - 0.0125) / 0.01, rel=0.01)


def test_findings() -> None:
    r = E.run()
    assert V.lake(r, V.TEXT, "sticker") / V.lake(r, V.BASE, "sticker") < 0.27 < 0.7 < V.lake(r, V.TEXT) / V.lake(r, V.BASE)
    snap = r["nightly snapshots"]
    assert all(snap[p]["total"] > snap[V.BASE]["total"] for p in list(E.POLICIES)[1:5])
    assert min(r["training set"], key=lambda p: r["training set"][p]["total"]) == "Intelligent-Tiering"
    assert r["audit trail"]["Deep Archive at 30 days"]["total"] < 0.15 * r["audit trail"][V.BASE]["total"]
