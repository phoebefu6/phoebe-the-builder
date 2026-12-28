"""late_facts.png / .svg: left, how much of a month's final number the warehouse holds k days after month-end;
right, the daily chart as it looks on one evening against the final figures. Computed from results.json."""

from __future__ import annotations

import json

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

INK, MUTED, VIOLET, PERI, PINK, SKY = "#1f2933", "#6b7684", "#5b4bb7", "#9aa5f0", "#d9669a", "#7cc4e8"


def main() -> None:
    res = json.load(open("results.json"))
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(15, 6.4))
    c = res["curve"]
    k = np.array(c["k"][:31])
    mean, lo, hi = (np.array(c[x][:31]) * 100 for x in ("mean", "min", "max"))
    a1.fill_between(k, lo, hi, color=PERI, alpha=0.35, lw=0, label="range over 21 months")
    a1.plot(k, mean, color=VIOLET, lw=2.2, marker="o", ms=4, label="mean")
    a1.axhline(100, color=MUTED, lw=0.8)
    for kk, dy in ((0, -0.32), (3, -0.32), (7, -0.3), (14, -0.3)):
        a1.annotate(f"+{kk} d: {mean[kk]:.2f}%", (kk, mean[kk]), (kk + 1.2, mean[kk] + dy), fontsize=10.5, color=INK,
                    arrowprops={"arrowstyle": "-", "color": MUTED, "lw": 0.8})
    a1.set_ylim(96.6, 100.25)
    a1.set_xlabel("days after month-end when the number is taken", fontsize=10)
    a1.set_ylabel("share of the month's final revenue, %", fontsize=10)
    a1.legend(frameon=False, fontsize=10, loc="lower right")
    a1.set_title("The month is not finished when the month ends", loc="left", fontsize=12, color=INK)

    e = res["edge"]
    x = np.arange(len(e["dates"]))
    final, seen = np.array(e["final"]) / 1000, np.array(e["seen"]) / 1000
    a2.bar(x, final, 0.72, color="#eab3cc", label="final figure, once everything has landed", zorder=2)
    a2.bar(x, seen, 0.72, color=VIOLET, label="in the warehouse that evening", zorder=3)
    for xx, s, f in zip(x[-4:], seen[-4:], final[-4:]):
        a2.text(xx, f + 0.25, f"{s / f:.0%}", ha="center", fontsize=10, color=INK)
    a2.set_xticks(x)
    a2.set_xticklabels(e["dates"], fontsize=8.5, rotation=45, ha="right")
    a2.set_ylim(0, final.max() * 1.28)
    a2.set_ylabel("daily revenue, thousands", fontsize=10)
    a2.legend(frameon=False, fontsize=10, loc="upper left")
    a2.set_title("The daily chart always dips at the right edge", loc="left", fontsize=12, color=INK)
    for ax in (a1, a2):
        for sp in ("top", "right"):
            ax.spines[sp].set_visible(False)
        ax.tick_params(colors=INK)
    fig.text(0.01, 0.01, "Fictional shop with assumed feed lags (web same day, store next day, marketplace three "
             "days, 1.5% late corrections). Every number was computed in DuckDB 1.5.3.", fontsize=8.5, color=MUTED)
    plt.tight_layout(rect=(0, 0.03, 1, 1))
    plt.savefig("late_facts.png", dpi=150)
    plt.savefig("late_facts.svg")


if __name__ == "__main__":
    main()
