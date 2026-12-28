"""Engine checks where the right answer is known by hand."""

from __future__ import annotations

import explore as E
import pandas as pd
import pytest


def tiny() -> pd.DataFrame:
    """Four orders in Mar 2026 by hand: 100 same day, 50 next day (31 Mar), 30 three days late (30 Mar), 20 forty days."""
    ev = pd.to_datetime(["2026-03-10", "2026-03-31", "2026-03-30", "2026-03-15"])
    lag = [0, 1, 3, 40]
    return pd.DataFrame({"order_id": [1, 2, 3, 4], "event_date": ev, "feed": ["web", "store", "marketplace", "web"],
                         "amount": [100.0, 50.0, 30.0, 20.0], "lag_days": lag, "late": [False, False, False, True],
                         "loaded_date": ev + pd.to_timedelta(lag, unit="D")})


def test_close_snapshot_by_hand() -> None:
    t = E.close_table(E.connect(tiny()), [0, 1, 2, 3, 30], first="2026-03-01", last="2026-04-01")
    assert list(t.seen) == [100.0, 150.0, 180.0, 180.0, 200.0] and set(t.final) == {200.0}


def test_gap_owner_by_hand() -> None:
    g = E.gap_owner(E.connect(tiny()), 0, first="2026-03-01", last="2026-04-01")
    assert dict(zip(g.who, g.missing)) == {"store": 50.0, "marketplace": 30.0, "late corrections": 20.0}


def test_loader_drops_what_is_older_than_the_lookback() -> None:
    con = E.connect(tiny())
    kw = {"first": "2026-03-01", "last": "2026-04-01"}
    # no lookback: order 2 (31 Mar, lands 1 Apr) is newer than the mark and loads; order 3 (30 Mar, lands 2 Apr)
    # is by then older than the mark and never loads; order 4 (15 Mar, lands 24 Apr) never loads
    assert E.hwm_loader(con, 0, **kw).loaded.sum() == 150.0
    assert E.hwm_loader(con, 3, **kw).loaded.sum() == 180.0
    assert E.hwm_loader(con, 40, **kw).loaded.sum() == 200.0


def test_append_only_lookback_duplicates() -> None:
    r = E.hwm_loader(E.connect(tiny()), 3, append_only=True, first="2026-03-01", last="2026-04-01")
    assert r.n_rows.sum() > r.n_orders.sum()


def test_world_matches_its_stated_assumptions() -> None:
    df = E.make_orders(days=200)
    share = df[~df.late].feed.value_counts(normalize=True)
    assert share["web"] == pytest.approx(0.70, abs=0.01) and share["marketplace"] == pytest.approx(0.10, abs=0.01)
    assert df.late.mean() == pytest.approx(E.LATE_SHARE, abs=0.002)
    assert df[df.late].lag_days.between(4, E.MAX_LAG).all()
    assert set(df[~df.late].groupby("feed").lag_days.max().items()) == {("web", 0), ("store", 1), ("marketplace", 3)}


def test_everything_lands_and_snapshots_only_grow() -> None:
    con = E.connect(E.make_orders(days=200), con=None)
    t = E.close_table(con, [0, 3, 7, E.MAX_LAG], first="2025-02-01", last="2025-05-01")
    assert (t[t.k == E.MAX_LAG].seen.round(2) == t[t.k == E.MAX_LAG].final.round(2)).all()
    for _, m in t.groupby("mth"):
        assert m.seen.is_monotonic_increasing


def test_arrival_and_event_booking_hold_the_same_total() -> None:
    con = E.connect(E.make_orders(days=200))
    t = E.load_month_table(con, first="2025-01-01", last="2026-01-01")
    assert t.by_event.sum() == pytest.approx(t.by_load.sum())


def test_outage_moves_only_the_named_files() -> None:
    df = E.make_orders()
    out = E.outage_world(df)
    moved = out.loaded_date != df.loaded_date
    assert moved.sum() > 0 and set(out[moved].feed) == {"store"}
    assert (out[moved].loaded_date == pd.Timestamp("2026-07-06")).all() and out.amount.sum() == df.amount.sum()


def test_days_to_complete() -> None:
    curve = pd.DataFrame({"mth": ["a"] * 3 + ["b"] * 3, "k": [0, 1, 2] * 2,
                          "seen": [90, 99, 100, 99.95, 100, 100], "final": [100.0] * 6})
    assert E.days_to_complete(curve, 0.999) == [2, 0]
