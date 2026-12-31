"""season.png / .svg: left, one shop's sales, adjusted sales and true level; right, a real December lift fading.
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
    ex, seen = res["example"], res["december_lift_seen"]
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(15, 6.4))
    x = 2022 + np.arange(len(ex["sales"])) / 12
    a1.plot(x, ex["sales"], color=PERI, lw=1.6, label="sales, not adjusted")
    a1.plot(x, ex["adjusted"], color=VIOLET, lw=2.2, label="adjusted with STL")
    a1.plot(x, ex["level"], color=PINK, lw=2.2, ls="--", label="true underlying level")
    lo, hi = min(ex["sales"]), max(ex["sales"])
    a1.set_ylim(lo - 0.05 * (hi - lo), hi + 0.3 * (hi - lo))
    a1.set_ylabel("monthly sales, fictional units", fontsize=10)
    a1.legend(frameon=False, fontsize=10, loc="upper left")
    a1.set_title("One shop: the season out, the level left", loc="left", fontsize=12, color=INK)
    yrs = [2023, 2024, 2025, 2026]
    for m, name, colour, dy in (("classical", "classical (12-month average)", SKY, 3), ("average", "month averages", PERI, -7),
                                ("stl_robust", "STL, robust", PINK, 4), ("stl", "STL", VIOLET, -8)):
        s = np.array(seen[m]) * 100
        a2.plot(yrs, s, color=colour, lw=2.2, marker="o", label=name)
        for xi, v in zip(yrs, s):
            if xi == 2023 and m == "stl_robust":
                continue  # sits between two other labels at the first close; the value is in evidence.txt
            side = xi == 2024 and m.startswith("stl")  # beside the point: the lines and the zero line are too close
            a2.text(xi + (0.07 if side else 0), v + (2.5 if side else dy), f"{v:.0f}%",
                    ha="left" if side else "center", fontsize=9.5, color=INK)
    a2.axhline(0, color=MUTED, lw=0.8)
    a2.set_xticks(yrs)
    a2.set_xlim(2022.7, 2026.3)
    a2.set_ylim(-24, 132)
    a2.set_xlabel("December close", fontsize=10)
    a2.set_ylabel("share of the real lift still visible, %", fontsize=10)
    a2.legend(frameon=False, fontsize=10, loc="upper right", ncol=2)
    a2.set_title("A real 20% December campaign becomes \"the season\"", loc="left", fontsize=12, color=INK)
    for ax in (a1, a2):
        for sp in ("top", "right"):
            ax.spines[sp].set_visible(False)
        ax.tick_params(colors=INK)
    fig.text(0.01, 0.01, "Fictional data, seeded: 100 shops, 120 months, log-scale adjustment. Right: median over shops.",
             fontsize=8.5, color=MUTED)
    plt.tight_layout(rect=(0, 0.03, 1, 1))
    plt.savefig("season.png", dpi=150)
    plt.savefig("season.svg")


if __name__ == "__main__":
    main()
