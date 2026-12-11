"""The findings the README states, asserted against the engine."""

from __future__ import annotations

import json
import os

import explore as E
import numpy as np
import pytest


@pytest.fixture(scope="module")
def r() -> dict:
    return {k: E.run(227, hz)["strategies"] for k, hz in {"stall": ("producer stall",), "idle": ("idle partition",),
                                                           "off": ("offline couriers",), "all": E.HAZARDS}.items()}


def test_global_watermark_drops_the_stalled_backlog_and_min_waits(r: dict) -> None:
    s = r["stall"]
    assert s["global watermark, 2 min"]["dropped"] > 600
    assert s["per-partition min, 2 min"]["dropped"] == 0
    assert s["per-partition min, 2 min"]["lat_max"] >= 1400


def test_idle_timeout_cannot_tell_idle_from_stalled(r: dict) -> None:
    assert r["idle"]["per-partition min, 2 min"]["lat_p99"] > 4 * 3600
    assert r["idle"]["per-partition min, 2 min, idle 1 min"]["lat_p99"] < 600
    assert (r["stall"]["per-partition min, 2 min, idle 1 min"]["dropped"]
            == r["stall"]["global watermark, 2 min"]["dropped"])


def test_late_data_is_concentrated(r: dict) -> None:
    x = r["off"]["global watermark, 2 min"]
    assert x["under_dropped_pct"] > 30 and x["rest_dropped_pct"] < 0.1


def test_updates_end_exact_but_first_answer_wrong(r: dict) -> None:
    x = r["all"]["per-partition min + idle + 2 h updates"]
    assert x["final_wrong"] == 0 and x["first_wrong"] > 200 and x["updates"] == \
        r["all"]["per-partition min, 2 min, idle 1 min"]["dropped"]


def test_watermark_is_monotone_and_min_never_ahead_of_global() -> None:
    ev = E.make_events(np.random.default_rng(3))
    g = E.watermark(ev, "global", 120, None)
    m = E.watermark(ev, "min", 120, None)
    assert np.all(np.diff(g) >= 0) and np.all(np.diff(m) >= 0)
    assert np.all(m <= g)


def test_no_event_lost_without_hazards_or_with_batch() -> None:
    x = E.run(5, ())["strategies"]
    assert x["per-partition min, 2 min"]["dropped"] == 0 and x["nightly batch at 01:00"]["final_wrong"] == 0


def test_committed_evidence_numbers() -> None:
    if not os.path.exists("results.json"):
        pytest.skip("evidence not built yet")
    s = json.load(open("results.json"))["seeds"]
    assert max(s["per-partition min + idle + 2 h updates"]["final_wrong"]) == 0
    assert min(s["global watermark, 2 min"]["under_dropped_pct"]) > 30
    assert min(s["per-partition min, 2 min"]["lat_p99"]) > 4 * 3600
