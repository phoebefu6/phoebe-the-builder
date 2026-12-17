"""storage_tiering.png / .svg: left, the cut each policy promises against the cut on the bill; right, each dataset's
bill under each policy as a share of leaving it in Standard."""

from __future__ import annotations

import json

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.colors import LinearSegmentedColormap, TwoSlopeNorm  # noqa: E402

INK, MUTED, VIOLET, PERI, PINK = "#1f2933", "#6b7684", "#5b4bb7", "#9aa5f0", "#d9669a"
BASE = "leave in Standard"


def main() -> None:
    r = json.load(open("results.json"))["r"]
    pols = [p for p in next(iter(r.values())) if p != BASE]
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(15, 6.4), gridspec_kw={"width_ratios": [1, 1.45]})

    def cut(p: str, key: str) -> float:
        return 100 * (1 - sum(d[p][key] for d in r.values()) / sum(d[BASE][key] for d in r.values()))

    for i, p in enumerate(pols):
        s, t = cut(p, "sticker"), cut(p, "total")
        a1.plot([t, s], [i, i], color=PERI, lw=3, zorder=1)
        a1.scatter(s, i, s=110, facecolors="white", edgecolors=VIOLET, lw=1.8, zorder=2,
                   label="promised by the storage rates" if i == 0 else None)
        a1.scatter(t, i, s=110, color=VIOLET, zorder=2, label="on the bill" if i == 0 else None)
        a1.text(s + 3, i, f"{s:.0f}%", va="center", fontsize=9.5, color=MUTED)
        a1.text(t - 3, i, f"{t:.0f}%", va="center", ha="right", fontsize=9.5, color=INK)
    a1.set_yticks(range(len(pols)), pols, fontsize=9.5)
    a1.set_ylim(len(pols) - 0.4, -0.6)
    a1.set_xlim(0, 95)
    a1.set_xlabel("cut in the yearly bill, %", color=INK)
    a1.set_title("Every policy promises more than it saves", loc="left", fontsize=12, color=INK)
    a1.legend(frameon=False, fontsize=9, loc="upper center", bbox_to_anchor=(0.45, -0.12), ncol=2)
    for s in ("top", "right"):
        a1.spines[s].set_visible(False)

    names = list(r)
    grid = [[100 * r[n][p]["total"] / r[n][BASE]["total"] for p in pols] for n in names]
    cmap = LinearSegmentedColormap.from_list("c", [PERI, "#ffffff", PINK])
    a2.imshow(grid, cmap=cmap, norm=TwoSlopeNorm(100, 0, 200), aspect="auto")
    for i, n in enumerate(names):
        for j, p in enumerate(pols):
            w = r[n][p]["waits"]
            a2.text(j, i, f"{grid[i][j]:.0f}%" + ("\nreads wait" if w else ""), ha="center", va="center", fontsize=9.5, color=INK)
    a2.set_xticks(range(len(pols)), [p.replace(" at ", "\nat ").replace("textbook ", "textbook\n").replace("-T", "-\nT") for p in pols],
                  fontsize=9)
    a2.set_yticks(range(len(names)), names, fontsize=9.5)
    a2.tick_params(length=0)
    a2.set_title("Bill as a share of leaving it in Standard (pink = dearer)", loc="left", fontsize=12, color=INK)
    for s in a2.spines.values():
        s.set_visible(False)
    fig.text(0.01, 0.01, "Fictional datasets, AWS us-east-1 list prices of 2026-12-14, first year after switching the rule on. "
             "S3 skips objects under 128 KB by default, so the 20 KB logs never move.", fontsize=8.5, color=MUTED)
    plt.tight_layout(rect=(0, 0.04, 1, 1))
    plt.savefig("storage_tiering.png", dpi=150)
    plt.savefig("storage_tiering.svg")


if __name__ == "__main__":
    main()
