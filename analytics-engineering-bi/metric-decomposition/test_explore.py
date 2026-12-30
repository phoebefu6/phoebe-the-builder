"""The bridges do what their names say."""

from __future__ import annotations

import explore as E
import numpy as np

B, A = E.make_pairs(n=400, sd=0.2, seed=3)
TOTAL = A.prod(axis=1) - B.prod(axis=1)


def test_exact_bridges_add_up() -> None:
    for f in (E.shapley, E.lmdi, E.rescaled, lambda b, a: E.waterfall(b, a, (2, 0, 1))):
        assert np.allclose(f(B, A).sum(axis=1), TOTAL)


def test_one_at_a_time_leaves_a_residual_with_opposite_sign_to_after_base() -> None:
    r1, r2 = TOTAL - E.one_at_a_time(B, A).sum(axis=1), TOTAL - E.after_base(B, A).sum(axis=1)
    assert np.abs(r1).min() > 0 and (np.sign(r1) != np.sign(r2)).mean() > 0.95


def test_worked_example() -> None:
    t = E.bridge_table((100_000, 0.03, 60), (115_000, 0.0285, 69.6))
    assert round(t["total"]) == 48114 and t["waterfall_tops"] == [0, 2]
    assert np.allclose(t["rows"]["one_at_a_time"], [27000, -9000, 28800])


def test_single_driver_change_is_the_same_under_every_bridge() -> None:
    b, a = np.array([[100.0, 0.5, 20.0]]), np.array([[130.0, 0.5, 20.0]])
    for f in E.METHODS.values():
        assert np.allclose(f(b, a), [[300.0, 0.0, 0.0]])


def test_lmdi_has_no_answer_on_zero_or_negative_and_shapley_does() -> None:
    b, a = np.array([[0.0, 10.0, 0.1], [50.0, 10.0, -0.02]]), np.array([[40.0, 11.0, 0.12], [60.0, 10.0, 0.05]])
    assert np.isnan(E.lmdi(b, a)).all()
    assert np.allclose(E.shapley(b, a).sum(axis=1), a.prod(axis=1) - b.prod(axis=1))


def test_chained_bridges_add_up_but_split_differently() -> None:
    p = E.make_path(n=200, seed=5)
    one, ch = E.shapley(p[:, 0], p[:, -1]), E.chained(E.shapley, p)
    assert np.allclose(one.sum(axis=1), ch.sum(axis=1)) and not np.allclose(one, ch)


def test_lmdi_is_unchanged_when_a_driver_is_split() -> None:
    b4, a4 = E.make_pairs(n=200, sd=0.2, seed=9, base=(1000.0, 0.3, 0.1, 50.0))
    l3 = E.lmdi(E.merge(b4, 1, 2), E.merge(a4, 1, 2))
    assert np.allclose(l3, E.merge_sum(E.lmdi(b4, a4)))


def test_seeded() -> None:
    assert np.array_equal(E.make_pairs(seed=1)[1], E.make_pairs(seed=1)[1])
