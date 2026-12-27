"""Engine checks where the right answer is known by hand or by the textbook."""

from __future__ import annotations

import explore as E
import numpy as np


def test_theory_is_the_textbook_figure() -> None:
    assert round(E.theory(6), 4) == 0.13 and round(E.theory(14), 4) == 0.0081


def test_hand_sketch_ignores_duplicates_and_order() -> None:
    ids = E.fresh_ids(np.random.default_rng(1), 5_000)
    a = E.hll(ids, 10)
    assert a == E.hll(np.tile(ids, 5), 10) == E.hll(ids[::-1], 10)


def test_hand_sketch_error_tracks_the_register_count() -> None:
    rng = np.random.default_rng(2)
    groups = [E.fresh_ids(rng, 20_000) for _ in range(60)]
    sd = {p: float(np.std([E.hll(g, p) / len(g) - 1 for g in groups], ddof=1)) for p in E.HAND_P}
    assert sd[6] > sd[10] > sd[14]
    for p in E.HAND_P:
        assert 0.6 * E.theory(p) < sd[p] < 1.5 * E.theory(p), (p, sd[p])


def test_small_counts_are_near_exact_in_the_hand_sketch() -> None:
    assert round(E.hll(np.arange(10), 14)) == 10


def test_real_readers_return_the_exact_count_as_truth() -> None:
    got = E.count_one(np.tile(np.arange(1, 1_001), 3))
    assert got["exact"] == 1_000 and abs(got["polars"] - 1_000) <= 30 and abs(got["duckdb"] - 1_000) <= 500


def test_duckdb_is_far_wider_than_polars() -> None:
    rng = np.random.default_rng(3)
    c = E.count_groups(E.table([E.fresh_ids(rng, 5_000) for _ in range(80)]))
    exact = c["exact"].to_numpy()
    duck = E.summary(E.rel_err(c["duckdb"].to_numpy(), exact))["sd"]
    pol = E.summary(E.rel_err(c["polars"].to_numpy(), exact))["sd"]
    assert duck > 5 * pol and pol < 0.02


def test_count_groups_is_deterministic_across_threads() -> None:
    t = E.table([E.fresh_ids(np.random.default_rng(4), 30_000) for _ in range(4)])
    assert E.count_groups(t, threads=1).equals(E.count_groups(t, threads=4))


def test_two_weeks_sizes_and_overlap() -> None:
    last, this = E.two_weeks(np.random.default_rng(5), 1_000, 0.10, 0.8)
    assert len(last) == 1_000 and len(this) == 1_100
    assert len(set(last) & set(this)) == 800
