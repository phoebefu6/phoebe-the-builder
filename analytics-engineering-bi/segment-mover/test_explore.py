"""Engine checks: the shift-share split reconciles exactly, BH is calibrated, and the slice set is what we say."""

from __future__ import annotations

import explore as E
import numpy as np


def test_slice_count_and_plant() -> None:
    assert len(E.SLICES) == 107 and E.PLANTED_CELLS.sum() == 10
    assert abs(E.cell_shares().sum() - 1) < 1e-12 and abs(E.cell_shares(mix=True).sum() - 1) < 1e-12


def test_mix_world_changes_no_rate_and_paid_social_share() -> None:
    s = E.cell_shares(mix=True)
    ps = np.array([c[2] == "paid_social" for c in E.CELLS])
    assert abs(s[ps].sum() - E.MIX_SHARE) < 1e-12
    assert np.array_equal(E.cell_rates(), E.cell_rates(plant=False))


def test_shift_share_reconciles_exactly() -> None:
    rng = np.random.default_rng(0)
    for w in ("planted", "mix", "null"):
        d = E.decompose(*E.draw(w, rng))
        assert abs(d["rate"] + d["mix"] - d["total"]) < 1e-12


def test_bh_matches_hand_example() -> None:
    p = np.array([0.001, 0.008, 0.039, 0.041, 0.042, 0.06, 0.074, 0.205, 0.212, 0.216])
    assert E.bh(p).sum() == 2


def test_mix_first_is_right_in_every_world_most_of_the_time() -> None:
    for w, floor in (("planted", 0.5), ("mix", 0.95), ("null", 0.9)):
        assert E.correct(w, seeds=60)["mix_first"] >= floor
