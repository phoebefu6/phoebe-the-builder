"""The engine bills what it says, and the headline findings hold."""

from __future__ import annotations

import explore as E
import pytest

A = E.ASSUMPTIONS


def test_billing_minimum_and_idle_tail() -> None:
    assert E.billed(1.0, 24, A) == pytest.approx(61.0)
    assert E.billed(0.0, 24, {**A, "auto_suspend_s": 0.0}) == pytest.approx(60.0)
    assert E.billed(500.0, 288, A) == pytest.approx(300.0), "a warehouse that never suspends bills the day, not more"


def test_load_shapes() -> None:
    full = E.run_seconds("full", 1e6, 1e3, A)
    incr = E.run_seconds("incr", 1e6, 1e3, A)
    merge = E.run_seconds("merge", 1e6, 1e3, A)
    assert full["loaded"] == 1e6 and incr["loaded"] == merge["loaded"] == 1e3
    assert incr["work"] < merge["work"] < full["work"]


def test_unread_pipeline_is_switched_off_and_saves_everything() -> None:
    s = E.study()
    r = s["rows"]["legacy KPI report"]
    assert r["fix"] == "switch it off" and r["saved"] == pytest.approx(r["m"]["total cost"])
    assert r["m"]["cost per read"] == float("inf")


def test_unfixable_pipelines_save_nothing() -> None:
    s = E.study()
    for n in ("orders (incremental)", "clickstream", "finance ledger"):
        assert s["rows"][n]["saved"] == pytest.approx(0.0, abs=1e-9)


def test_headline_findings() -> None:
    s = E.study()
    cheap = min(s["rows"], key=lambda n: s["rows"][n]["m"]["cost per row loaded"])
    assert cheap == "orders (full rebuild)"
    assert s["score"]["cost per row loaded"]["rho"] < 0.2 and s["score"]["total cost"]["rho"] > 0.8
    assert s["true_top"] == "fx rates"
    sh = E.study(a={**A, "auto_suspend_s": 0.0, "min_billed_s": 0.0})
    assert sh["true_top"] == "orders (full rebuild)"


def test_spearman_against_known_values() -> None:
    assert E.spearman([1, 2, 3], [10, 20, 30]) == pytest.approx(1.0)
    assert E.spearman([1, 2, 3], [30, 20, 10]) == pytest.approx(-1.0)
    assert list(E.ranks([5.0, float("inf"), 1.0])) == [2.0, 1.0, 3.0]


def test_seeded() -> None:
    a, b = E.study(7), E.study(7)
    assert a["rows"]["fx rates"]["m"] == b["rows"]["fx rates"]["m"]
