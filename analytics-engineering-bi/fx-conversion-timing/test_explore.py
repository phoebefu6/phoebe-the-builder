"""Engine checks where the right answer is known by hand."""

from __future__ import annotations

import explore as E
import numpy as np
import pandas as pd
import pytest


def tiny() -> tuple:
    """One currency, Feb to Apr 2026. Rate is 1.0 in February, 2.0 in March except 4.0 on 31 March, 5.0 in April."""
    idx = pd.date_range("2026-02-01", "2026-04-30", freq="D")
    r = np.where(idx.month == 2, 1.0, np.where(idx.month == 3, 2.0, 5.0))
    r[idx == pd.Timestamp("2026-03-31")] = 4.0
    rates = pd.DataFrame({"EUR": r}, index=idx)
    inv = pd.to_datetime(["2026-03-10", "2026-03-31"])
    led = pd.DataFrame({"invoice_id": [1, 2], "ccy": ["EUR", "EUR"], "invoice_date": inv, "local": [100.0, 100.0],
                        "pay_date": pd.to_datetime(["2026-04-10", "2026-04-30"]),
                        "month": pd.to_datetime(["2026-03-01", "2026-03-01"])})
    return led, rates


def test_each_convention_by_hand() -> None:
    led, rates = tiny()
    assert list(E.convert(led, rates, "spot")) == [200.0, 400.0]
    assert list(E.convert(led, rates, "month_end")) == [400.0, 400.0]
    assert list(E.convert(led, rates, "prior_month_end")) == [100.0, 100.0]
    assert list(E.convert(led, rates, "payment")) == [500.0, 500.0]
    assert list(E.convert(led, rates, "latest", "2026-02-15")) == [100.0, 100.0]
    assert E.convert(led, rates, "avg").iloc[0] == pytest.approx(100 * (30 * 2 + 4) / 31)


def test_monthly_and_gap_table() -> None:
    led, rates = tiny()
    g = E.gap_table(E.monthly(led, rates, ["spot", "month_end"]))
    assert g.total["month_end"] == pytest.approx(800 / 600 - 1) and g.mean_abs["spot"] == 0


def test_restatement_by_hand() -> None:
    led, rates = tiny()
    r = E.restatement(led, rates, [1, 30, 400])
    assert list(r.k) == [1, 30] and list(r.move) == pytest.approx([0.25, 0.25])


def test_ledger_is_flat_in_local_terms_and_seeded() -> None:
    a, b = E.make_ledger(), E.make_ledger()
    assert a.equals(b) and a.groupby("month").local.sum().nunique() == 1
    late = E.make_ledger(end_loaded=0.9)
    assert (late.invoice_date.dt.days_in_month - late.invoice_date.dt.day < 3).mean() > 0.85
    assert ((a.pay_date - a.invoice_date).dt.days.between(30, 60)).all()


def test_rates_hold_over_weekends_and_scale_with_volatility() -> None:
    r = E.make_rates()
    sat = r.index.dayofweek == 5
    assert np.allclose(r[sat].to_numpy(), r.shift(1)[sat].to_numpy())
    calm, wild = E.make_rates(vol_scale=0.5), E.make_rates(vol_scale=2.0)
    assert np.log(wild.EUR).diff().std() == pytest.approx(4 * np.log(calm.EUR).diff().std())


def test_average_definitions_differ_only_slightly() -> None:
    r = E.make_rates()
    a, inv = E.month_rates(r, "avg"), E.month_rates(r, "avg_inv")
    assert (inv <= a + 1e-12).all().all() and ((a / inv - 1).abs() < 0.001).all().all()


def test_two_decimal_rate_breaks_the_small_quote_only() -> None:
    led, rates = E.make_ledger(), E.make_rates()
    e = E.stored_rate_error(led, rates, 2)
    assert e.err["JPY"] > 0.3 and abs(e.err["EUR"]) < 0.001
    assert abs(E.stored_rate_error(led, rates, 2, inverse=True).err["JPY"]) < 0.0001
