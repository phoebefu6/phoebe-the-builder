"""Engine checks against hand-computed values."""

from __future__ import annotations

import explore as E
import numpy as np


def test_headline_by_hand() -> None:
    raw = E.value(E.points(), cap=False)
    assert raw["churn model"] == 60_000 * 0.05 * 420 * 0.8
    assert raw["self-serve BI"] == 4_000 * 6 * 85 * 1.0
    assert round(sum(raw.values())) == 6_641_220


def test_cap_never_exceeds_pool_and_leaves_other_lines() -> None:
    raw, cap = E.value(E.points(), cap=False), E.value(E.points())
    ret = ["churn model", "retention dashboard", "CRM segmentation"]
    assert abs(sum(cap[n] for n in ret) - 1.2e6) < 1e-6
    assert all(cap[n] == raw[n] for n in raw if n not in ret)


def test_cap_absorbs_a_retention_row() -> None:
    v = E.points()
    v["dash_saves"] = 10.0
    assert abs(E.total(v) - E.total(E.points())) < 1e-6


def test_tri_inv_matches_bounds_and_mode() -> None:
    u = np.array([0.0, 1.0])
    assert np.allclose(E.tri_inv(u, 1, 2, 4), [1, 4])
    c = (2 - 1) / (4 - 1)
    assert np.isclose(E.tri_inv(np.array([c]), 1, 2, 4)[0], 2)


def test_attack_monotone_and_rescue_breaks_even() -> None:
    rois = [s["roi"] for s in E.attack()]
    assert all(a >= b - 1e-12 for a, b in zip(rois, rois[1:]))
    assert E.rescue()[-1]["roi"] >= 1


def test_seed_stable() -> None:
    assert np.array_equal(E.simulate(n=500, seed=3), E.simulate(n=500, seed=3))
