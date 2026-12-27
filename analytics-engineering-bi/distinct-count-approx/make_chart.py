"""approx_audit.png / .svg: left, the error of each reader on 100 tables of 100,000 distinct ids; right, how often the
weekly report shows a fall when unique visitors really rose. Computed from results.json."""

from __future__ import annotations

import json

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

INK, MUTED, VIOLET, PERI, PINK, SKY = "#1f2933", "#6b7684", "#5b4bb7", "#9aa5f0", "#d9669a", "#7cc4e8"
GROWTHS = [0.01, 0.02, 0.05, 0.10, 0.20]


def main() -> None:
    res = json.load(open("results.json"))
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(15, 6.4))
    names = list(res["errors"])
    colours = [PINK, VIOLET, SKY, SKY, SKY]
    rng = np.random.default_rng(0)
    for i, (name, colour) in enumerate(zip(names, colours)):
        e = np.array(res["errors"][name]) * 100
        y = len(names) - 1 - i
        a1.scatter(e, y + rng.uniform(-0.22, 0.22, len(e)), s=16, color=colour, alpha=0.7, zorder=3)
        a1.text(47, y, f"sd {e.std(ddof=1):.1f}%", va="center", fontsize=10.5, color=INK)
    a1.axvline(0, color=MUTED, lw=0.8)
    a1.set_yticks(range(len(names)))
    a1.set_yticklabels(names[::-1], fontsize=10)
    a1.set_xlim(-50, 60)
    a1.set_xlabel("error of one answer, % of the exact count", fontsize=10)
    a1.set_title("100 tables of 100,000 distinct ids: how far off is one answer?", loc="left", fontsize=12, color=INK)

    x = np.arange(len(GROWTHS))
    w = 0.2
    bars = [("duckdb", "0.0", PINK, "DuckDB, all new visitors"), ("duckdb", "0.8", "#eab3cc", "DuckDB, 80% returning"),
            ("polars", "0.0", VIOLET, "polars, all new visitors"), ("polars", "0.8", PERI, "polars, 80% returning")]
    for j, (reader, ret, colour, label) in enumerate(bars):
        v = [res["flips"][f"{reader}|{ret}|{g}"] * 100 for g in GROWTHS]
        a2.bar(x + (j - 1.5) * w, v, w, color=colour, label=label, zorder=3)
        for xx, vv in zip(x + (j - 1.5) * w, v):
            a2.text(xx, vv + 0.8, f"{vv:.0f}", ha="center", fontsize=8.5, color=INK)
    a2.set_xticks(x)
    a2.set_xticklabels([f"+{g:.0%}" for g in GROWTHS], fontsize=10)
    a2.set_ylim(0, 58)
    a2.set_xlabel("true growth in unique visitors, week on week", fontsize=10)
    a2.set_ylabel("weeks where the report shows a fall, %", fontsize=10)
    a2.legend(frameon=False, fontsize=10, loc="upper right")
    a2.set_title("Visitors rose. How often does the report say they fell?", loc="left", fontsize=12, color=INK)
    for ax in (a1, a2):
        for sp in ("top", "right"):
            ax.spines[sp].set_visible(False)
        ax.tick_params(colors=INK)
    fig.text(0.01, 0.01, "Fictional random ids. DuckDB 1.5.3 and polars 1.41.2 were run, not modelled; the "
             "hand-written sketch follows the 2007 paper.", fontsize=8.5, color=MUTED)
    plt.tight_layout(rect=(0, 0.03, 1, 1))
    plt.savefig("approx_audit.png", dpi=150)
    plt.savefig("approx_audit.svg")


if __name__ == "__main__":
    main()
