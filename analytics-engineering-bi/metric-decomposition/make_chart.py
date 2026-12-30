"""bridges.png / .svg: left, one change split by every bridge; right, how often the bridges part as changes grow.
Computed from results.json."""

from __future__ import annotations

import json

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

INK, MUTED, VIOLET, PERI, PINK, SKY = "#1f2933", "#6b7684", "#5b4bb7", "#9aa5f0", "#d9669a", "#7cc4e8"


def main() -> None:
    res = json.load(open("results.json"))
    ex = res["example"]
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(15, 6.4))
    y = np.arange(3)[::-1]
    lo, hi = np.array(ex["low"]) / 1000, np.array(ex["high"]) / 1000
    a1.barh(y, hi - lo, left=lo, height=0.42, color=PERI, alpha=0.55, label="waterfall: range over the 6 bar orders")
    for key, label, colour, marker in (("one_at_a_time", "one at a time (does not add up)", PINK, "D"),
                                       ("shapley", "average of all orders (Shapley)", VIOLET, "o"),
                                       ("lmdi", "log-mean (LMDI)", SKY, "|")):
        a1.scatter(np.array(ex["rows"][key]) / 1000, y, color=colour, marker=marker, s=90 if marker != "|" else 420,
                   zorder=3, label=label, linewidths=2.2)
    for i in range(3):
        a1.text((lo[i] + hi[i]) / 2, y[i] + 0.3, f"{lo[i]:+.1f}k to {hi[i]:+.1f}k", fontsize=10, color=INK, ha="center")
    a1.axvline(0, color=MUTED, lw=0.8)
    a1.set_yticks(y)
    a1.set_yticklabels(["visits +15%", "conversion -5%", "order value +16%"], fontsize=11)
    a1.set_ylim(-0.7, 2.9)
    a1.set_xlim(-17, 38)
    a1.set_xlabel("bar on the revenue bridge, thousands (total change +48.1k)", fontsize=10)
    a1.legend(frameon=False, fontsize=10, loc="center left", bbox_to_anchor=(0.34, 0.5))
    a1.set_title("One change, and the largest bar depends on the order", loc="left", fontsize=12, color=INK)

    x = np.arange(len(res["sizes"]))
    split, med = np.array(res["order_split"]) * 100, np.array(res["residual_median"]) * 100
    a2.plot(x, split, color=VIOLET, lw=2.2, marker="o", label="waterfall orders name different largest bars, % of pairs")
    a2.plot(x, med, color=PINK, lw=2.2, marker="D", label="one-at-a-time bridge: median left over, % of the change")
    for xi, s, m in zip(x, split, med):
        a2.text(xi, s + 1.2, f"{s:.1f}%", ha="center", fontsize=10, color=VIOLET)
        a2.text(xi + 0.08, m - 2.0, f"{m:.1f}%", ha="left", fontsize=10, color=PINK)
    a2.set_xticks(x)
    a2.set_xticklabels([f"{s:.0%}" for s in res["sizes"]])
    a2.set_xlabel("typical change per driver", fontsize=10)
    a2.set_ylim(-3, 36)
    a2.set_xlim(-0.3, 4.6)
    a2.legend(frameon=False, fontsize=10, loc="upper left")
    a2.set_title("The larger the change, the more the bridges part", loc="left", fontsize=12, color=INK)
    for ax in (a1, a2):
        for sp in ("top", "right"):
            ax.spines[sp].set_visible(False)
        ax.tick_params(colors=INK)
    fig.text(0.01, 0.01, "Fictional data, seeded: revenue = visits x conversion x order value, 5,000 before/after pairs "
             "per size of change. A joint change has no true split.", fontsize=8.5, color=MUTED)
    plt.tight_layout(rect=(0, 0.03, 1, 1))
    plt.savefig("bridges.png", dpi=150)
    plt.savefig("bridges.svg")


if __name__ == "__main__":
    main()
