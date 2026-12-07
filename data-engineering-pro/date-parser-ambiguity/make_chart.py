"""date_parser_ambiguity.png / .svg: every reader x every date string, coloured by what it decided the string means."""

from __future__ import annotations

import json

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.colors import ListedColormap  # noqa: E402

INK, MUTED = "#1f2933", "#6b7684"
KINDS = [("as written", "the only reading", "#7fb38f"), ("MDY", "month first", "#5b8def"),
         ("DMY", "day first", "#49b6b0"), ("error", "refused with an error", "#f2c94c"),
         ("null", "empty, no error", "#e67e22"), ("filled", "partial date completed", "#8e5ea2"),
         ("wrong", "a date nobody wrote", "#c0392b")]
DARK = {"filled", "wrong", "MDY"}


def kind(outcome: str) -> int:
    k = {"MDY 19xx": "MDY", "DMY 19xx": "DMY", "rolled": "wrong", "misread": "wrong"}.get(outcome, outcome)
    return [x[0] for x in KINDS].index(k)


def main(src: str = "results.json", out: str = "date_parser_ambiguity") -> None:
    r = json.load(open(src))
    mx = r["matrix"]
    engs = list(mx)
    strs = list(next(iter(mx.values())))
    grid = [[kind(mx[e][s]["outcome"]) for s in strs] for e in engs]
    fig, ax = plt.subplots(figsize=(16, 8.6))
    ax.imshow(grid, cmap=ListedColormap([k[2] for k in KINDS]), vmin=0, vmax=len(KINDS) - 1, aspect="auto")
    for i, e in enumerate(engs):
        for j, s in enumerate(strs):
            p = mx[e][s]
            o = p["outcome"]
            if o in ("error",):
                txt = ""
            elif o == "null":
                txt = "null"
            else:
                txt = {"before year 1": "BC (Julian)"}.get(p["raw"], (p["raw"] or "")[:10])
            ax.text(j, i, txt, ha="center", va="center", fontsize=6.8,
                    color="white" if KINDS[grid[i][j]][0] in DARK else INK)
    ax.set_xticks(range(len(strs)), [f'"{s}"' for s in strs], rotation=35, ha="right", fontsize=9)
    ax.set_yticks(range(len(engs)), engs, fontsize=9.5)
    ax.xaxis.tick_top()
    ax.set_xticks(range(len(strs)), [f'"{s}"' for s in strs], rotation=35, ha="left", fontsize=9)
    ax.set_xticks([x - 0.5 for x in range(1, len(strs))], minor=True)
    ax.set_yticks([y - 0.5 for y in range(1, len(engs))], minor=True)
    ax.grid(which="minor", color="white", linewidth=1.5)
    ax.tick_params(which="minor", length=0)
    for sp in ax.spines.values():
        sp.set_visible(False)
    h = [plt.Rectangle((0, 0), 1, 1, color=k[2]) for k in KINDS]
    fig.legend(h, [k[1] for k in KINDS], loc="lower left", ncol=7, frameon=False, fontsize=9,
               bbox_to_anchor=(0.01, 0.0))
    fig.suptitle(f"Which day is 03/04/2026? {len(strs)} date strings through {len(engs)} readers",
                 x=0.01, ha="left", fontsize=14, color=INK, weight="bold")
    fig.text(0.01, 0.945, f"Each cell is the date the reader returned (run on {r['run_date']}). Purple and red cells "
             "are dates nobody wrote, returned with no error.", fontsize=10, color=MUTED)
    plt.tight_layout(rect=(0, 0.04, 1, 0.94))
    plt.savefig(f"{out}.png", dpi=150, facecolor="white")
    plt.savefig(f"{out}.svg", facecolor="white")


if __name__ == "__main__":
    main()
