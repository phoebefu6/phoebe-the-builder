"""int_overflow_cast.png / .svg: every tool x every out-of-range operation, coloured by what came back."""

from __future__ import annotations

import json

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.colors import ListedColormap  # noqa: E402

INK, MUTED = "#1f2933", "#6b7684"
KINDS = [("exact", "the true integer", "#7fb38f"), ("error", "refused with an error", "#f2c94c"),
         ("wrap", "wrapped (sign flips)", "#c0392b"), ("saturate", "clamped to the limit", "#e67e22"),
         ("silent other", "null, float or invented", "#8e5ea2"), ("n/a", "no such type or op", "#eef1f4")]
SHORT = {"int32 <- 2,147,483,648": "int32 <- 2^31", "int32 <- -2,147,483,649": "int32 <- -2^31-1",
         "int32 <- 3.0e9 (float)": "int32 <- 3e9 float", "int64 <- 1e19 (float)": "int64 <- 1e19 float",
         "int64 <- NaN (float)": "int64 <- NaN", "sum of int32 past 2^31": "sum int32 > 2^31",
         "sum of int64 past 2^63": "sum int64 > 2^63", "running total, int32": "running total int32"}


def kind(outcome: str) -> int:
    names = [k[0] for k in KINDS]
    return names.index(outcome) if outcome in names else names.index("silent other")


def main(src: str = "results.json", out: str = "int_overflow_cast") -> None:
    r = json.load(open(src))
    mx = r["matrix"]
    engs = list(mx)
    labs = list(next(iter(mx.values())))
    grid = [[kind(mx[e][lab]["outcome"]) for lab in labs] for e in engs]
    fig, ax = plt.subplots(figsize=(15, 8.2))
    ax.imshow(grid, cmap=ListedColormap([k[2] for k in KINDS]), vmin=0, vmax=len(KINDS) - 1, aspect="auto")
    for i, e in enumerate(engs):
        for j, lab in enumerate(labs):
            o = mx[e][lab]["outcome"]
            txt = {"silent other": o}.get(KINDS[grid[i][j]][0], o if o not in ("exact", "error", "n/a") else "")
            if mx[e][lab]["warned"]:
                txt += " (warned)"
            ax.text(j, i, txt, ha="center", va="center", fontsize=7.5,
                    color="white" if grid[i][j] in (2, 4) else INK)
    ax.set_xticks(range(len(labs)), [SHORT.get(lab, lab) for lab in labs], rotation=35, ha="right", fontsize=9)
    ax.set_yticks(range(len(engs)), engs, fontsize=9.5)
    ax.set_xticks([x - 0.5 for x in range(1, len(labs))], minor=True)
    ax.set_yticks([y - 0.5 for y in range(1, len(engs))], minor=True)
    ax.grid(which="minor", color="white", linewidth=1.5)
    ax.tick_params(which="minor", length=0)
    for s in ax.spines.values():
        s.set_visible(False)
    h = [plt.Rectangle((0, 0), 1, 1, color=k[2]) for k in KINDS]
    fig.legend(h, [k[1] for k in KINDS], loc="lower left", ncol=6, frameon=False, fontsize=9,
               bbox_to_anchor=(0.01, 0.0))
    fig.suptitle(f"The count went negative: {len(labs)} out-of-range integer operations through {len(engs)} tools",
                 x=0.01, ha="left", fontsize=14, color=INK, weight="bold")
    fig.text(0.01, 0.935, "Same value, same target type. Red, orange and purple cells returned a wrong answer with no error.",
             fontsize=10, color=MUTED)
    plt.tight_layout(rect=(0, 0.04, 1, 0.93))
    plt.savefig(f"{out}.png", dpi=150, facecolor="white")
    plt.savefig(f"{out}.svg", facecolor="white")


if __name__ == "__main__":
    main()
