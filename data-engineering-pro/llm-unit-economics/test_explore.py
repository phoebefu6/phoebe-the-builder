"""Engine checks against hand-computed values and a closed-form oracle."""

from __future__ import annotations

import explore as E
import numpy as np


def test_token_cost_by_hand() -> None:
    assert abs(E.token_cost("premium-large", 3_000, 300) - (3_000 * 15 + 300 * 75) / 1e6) < 1e-12
    assert round(E.list_price("premium-large") / E.list_price("budget-nano")) == 161


def test_simulation_matches_closed_form_without_retries() -> None:
    a = dict(E.ASSUMPTIONS, retries=0)
    for m in E.MODELS:
        sim = E.simulate([m], n=40_000, seed=7, a=a)["total"]
        exp = E.expected_single(m, a)
        assert abs(sim - exp) / exp < 0.04, (m, sim, exp)


def test_perfect_validator_means_no_escapes() -> None:
    r = E.simulate(["budget-nano"] * 3, n=5_000, a=dict(E.ASSUMPTIONS, detect=1.0))
    assert r["escaped"] == 0 and r["escape"] == 0


def test_retry_carries_failed_output_in_its_prompt() -> None:
    class Always:
        def random(self) -> float:
            return 0.999  # above every accuracy (fails) and below detect=1.0 (flagged)
    a = dict(E.ASSUMPTIONS, detect=1.0, sticky=0.0, false_alarm=0.0)
    r = E.run_task(Always(), ["premium-large"] * 2, "extract", a)  # type: ignore[arg-type]
    assert r["calls"] == 2 and r["to_human"] == 1
    first = E.token_cost("premium-large", 3_000, 300)
    second = E.token_cost("premium-large", 3_000 + 300 + 200, 300)
    assert abs(r["tokens"] - first - second) < 1e-12


def test_leader_same_in_every_seed() -> None:
    for s in range(1, 11):
        t = {n: E.simulate(c, n=5_000, seed=s)["total"] for n, c in E.policies().items()}
        assert min(t, key=t.get) == "premium-large"
        assert np.argmin([E.list_price(m) for m in E.MODELS]) == 3
