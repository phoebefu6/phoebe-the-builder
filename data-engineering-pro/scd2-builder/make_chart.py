"""scd2_builder.png / .svg: wrong point-in-time answers per builder, one hazard at a time and all together."""

from __future__ import annotations

import json
import math

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.colors import LinearSegmentedColormap  # noqa: E402

INK, MUTED = "#1f2933", "#6b7684"
CMAP = LinearSegmentedColormap.from_list("wrong", ["#b9dcc3", "#f2c94c", "#c0392b"])


def shade(v: int, top: int) -> float:
    return 0.0 if v <= 0 else 0.25 + 0.75 * math.log10(v + 1) / math.log10(top + 1)


def main(src: str = "results.json", out: str = "scd2_builder") -> None:
    r = json.load(open(src))
    names = list(r["main"])
    hazards = list(r["single"])
    key = "wrong as-of answers"
    grid = [[r["single"][h][n][key] for h in hazards] + [r["main"][n][key]] for n in names]
    lost = [r["main"][n]["versions lost"] for n in names]
    top, top_lost = max(max(g) for g in grid), max(lost)
    heads = [h.replace(" ", "\n", 1) for h in hazards] + ["every hazard\nat once"]
    fig, ax = plt.subplots(figsize=(15, 6.4))
    for i, row in enumerate(grid):
        for j, v in enumerate(row):
            x = j + (0.25 if j == len(row) - 1 else 0)
            ax.add_patch(plt.Rectangle((x, i), 0.96, 0.9, color=CMAP(shade(v, top))))
            ax.text(x + 0.48, i + 0.45, f"{v:,}", ha="center", va="center", fontsize=12, weight="bold",
                    color="white" if shade(v, top) > 0.8 else INK)
        x = len(row) + 0.5
        ax.add_patch(plt.Rectangle((x, i), 0.96, 0.9, color=CMAP(shade(lost[i], top_lost))))
        ax.text(x + 0.48, i + 0.45, f"{lost[i]:,}", ha="center", va="center", fontsize=12, weight="bold",
                color="white" if shade(lost[i], top_lost) > 0.8 else INK)
    for j, h in enumerate(heads):
        ax.text(j + 0.48 + (0.25 if j == len(heads) - 1 else 0), -0.12, h, ha="center", va="bottom", fontsize=9.5, color=INK)
    ax.text(len(heads) + 0.98, -0.12, f"versions lost,\nof {r['shape']['true versions']:,}", ha="center", va="bottom",
            fontsize=9.5, color=INK)
    ax.set_xlim(0, len(heads) + 1.5)
    ax.set_ylim(len(names), -0.95)
    ax.set_yticks([i + 0.45 for i in range(len(names))], names, fontsize=10.5, color=INK)
    ax.set_xticks([])
    ax.tick_params(axis="y", length=0)
    for sp in ax.spines.values():
        sp.set_visible(False)
    q = r["main"][names[0]]["as-of questions"]
    fig.suptitle(f"History was overwritten: wrong point-in-time answers per SCD2 builder, of {q:,} customer-days",
                 x=0.01, ha="left", fontsize=14, color=INK, weight="bold")
    fig.text(0.01, 0.925, "2,000 fictional customers, 120 days. Each cell asks every customer's tier, city and phone as of the end "
             "of every day. All seven builders score zero on the clean history. Zero is the right answer.",
             fontsize=10, color=MUTED)
    plt.tight_layout(rect=(0, 0, 1, 0.92))
    plt.savefig(f"{out}.png", dpi=150, facecolor="white")
    plt.savefig(f"{out}.svg", facecolor="white")


if __name__ == "__main__":
    main()
