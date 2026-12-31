"""The readers do what their names say."""

from __future__ import annotations

import explore as E
import numpy as np
import pytest

D = E.make_shops(n=4, seed=3)
Y = D["log_sales"]


def test_clean_series_gives_the_level_back() -> None:
    d = E.make_shops(n=1, seed=1, noise=0.0, drift=np.full((1, E.MONTHS), 0.004))
    y = (d["level"] + d["season"])[0]
    for m in E.ADJUSTERS:
        assert np.allclose(np.diff(E.adjust(y, m)), 0.004, atol=1e-3), m


def test_calendar_effect_averages_to_zero_by_month() -> None:
    c = E.calendar_effect()
    assert np.allclose([c[k::12].mean() for k in range(12)], 0)
    assert abs(E.weighted_days("2026-02", 1)[0] - 28.0) < 1e-9  # four of each weekday


def test_vintages_never_see_the_future() -> None:
    ends = np.array([80, 90])
    changed = Y.copy()
    changed[:, 91:] += 5
    for m in ("average", "classical", "stl"):
        a, b = E.vintages(Y, m, ends), E.vintages(changed, m, ends)
        assert np.array_equal(a, b, equal_nan=True) and np.isnan(a[:, 0, 81:]).all()


def test_stl_absorbs_a_new_rise_and_classical_does_not() -> None:
    up = Y[0].copy()
    up[-1] += np.log(1.1)
    got = {m: (E.adjust(up, m)[-1] - E.adjust(Y[0], m)[-1]) / np.log(1.1) for m in ("classical", "stl")}
    assert got["stl"] < 0.6 < 0.95 < got["classical"]


def test_bad_input_is_refused() -> None:
    with pytest.raises(ValueError, match="25 months"):
        E.adjust(Y[0, :24], "stl")
    with pytest.raises(ValueError, match="zero or negative"):
        E.read_series(np.r_[np.exp(Y[0, :40]), 0.0], "2017-01")


def test_read_series_starting_mid_year() -> None:
    frame, says = E.read_series(np.exp(Y[0, 5:70]), "2017-06")
    assert len(frame) == 65 and str(frame.index[0].date()) == "2017-06-01"
    assert abs(says["raw_mom"] - np.expm1(Y[0, 69] - Y[0, 68])) < 1e-9
