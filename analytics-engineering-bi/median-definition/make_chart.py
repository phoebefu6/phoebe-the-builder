"""quantile_audit.png / .svg: left, twelve tickets and what ten readers call the p95; right, teams passing one target.
Left is computed from explore.py, right comes from results.json."""

from __future__ import annotations

import json

import matplotlib

matplotlib.use("Agg")
import explore as E  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

INK, MUTED, VIOLET, PERI, PINK, SKY = "#1f2933", "#6b7684", "#5b4bb7", "#9aa5f0", "#d9669a", "#7cc4e8"
SHORT = {"duck_cont": "DuckDB quantile_cont", "duck_disc": "DuckDB quantile", "duck_approx": "DuckDB approx_quantile",
         "sqlite_offset": "SQLite LIMIT 1 OFFSET", "pandas": "pandas quantile", "polars": "polars quantile",
         "std_default": "Python quantiles", "std_inclusive": "Python quantiles, inclusive",
         "arrow": "Arrow quantile", "arrow_tdigest": "Arrow tdigest"}


def main() -> None:
    teams = json.load(open("results.json"))["teams"]["20"]
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(15, 6.4))
    q = E.read_all(np.array(E.SMALL), 0.95)
    order = sorted(q, key=lambda k: q[k])
    for v in E.SMALL:
        a1.axvline(v, color=PERI, lw=0.8, alpha=0.6, zorder=0)
    for i, k in enumerate(order):
        beyond = q[k] > max(E.SMALL)
        a1.scatter(q[k], i, s=90, color=PINK if beyond else VIOLET, zorder=3)
        a1.text(q[k] + 2, i, f"{q[k]:.2f}", va="center", fontsize=10, color=INK,
                bbox={"facecolor": "white", "edgecolor": "none", "pad": 1})
    a1.set_yticks(range(len(order)))
    a1.set_yticklabels([SHORT[k] for k in order], fontsize=10)
    a1.set_xlim(0, 124)
    a1.set_xlabel("hours; thin lines are the twelve tickets", fontsize=10)
    a1.set_title("p95 of the same twelve tickets: 60 to 107 hours", loc="left", fontsize=12, color=INK)

    passes = teams["passes"]
    order = sorted(passes, key=lambda k: passes[k])
    a2.barh(range(len(order)), [passes[k] for k in order], color=SKY, height=0.65)
    for i, k in enumerate(order):
        a2.text(passes[k] + 2, i, str(passes[k]), va="center", fontsize=10, color=INK,
                bbox={"facecolor": "white", "edgecolor": "none", "pad": 1}, zorder=4)
    a2.axvline(teams["truly"], color=INK, lw=1.2, ls="--")
    a2.text(teams["truly"] + 2, len(order) - 0.35, f"truly within target: {teams['truly']}", ha="left", va="bottom",
            fontsize=9.5, color=INK)
    a2.set_ylim(-0.6, len(order) + 0.2)
    a2.set_yticks(range(len(order)))
    a2.set_yticklabels([SHORT[k] for k in order], fontsize=10)
    a2.set_xlim(0, 175)
    a2.set_xlabel("teams with 'p95 at most 90 hours', out of 200, 20 tickets each", fontsize=10)
    a2.set_title("Same tickets, same target, a different number of teams pass", loc="left", fontsize=12, color=INK)
    for ax in (a1, a2):
        for s in ("top", "right"):
            ax.spines[s].set_visible(False)
        ax.tick_params(colors=INK)
    fig.text(0.01, 0.01, "Fictional ticket resolution times. Every reader was run, not modelled.",
             fontsize=8.5, color=MUTED)
    plt.tight_layout(rect=(0, 0.03, 1, 1))
    plt.savefig("quantile_audit.png", dpi=150)
    plt.savefig("quantile_audit.svg")


if __name__ == "__main__":
    main()
