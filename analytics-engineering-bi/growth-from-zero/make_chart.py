"""growth_audit.png / .svg: left, the growth column a report prints for loss-making lines against the dollars they
really moved; right, the 'average growth' headline from each reader of the same rows. Computed from explore.py and
results.json."""

from __future__ import annotations

import json

import matplotlib

matplotlib.use("Agg")
import explore as E  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

INK, MUTED, VIOLET, PERI, PINK, SKY = "#1f2933", "#6b7684", "#5b4bb7", "#9aa5f0", "#d9669a", "#7cc4e8"
SHORT = {"growth of the total, SUM(new) / SUM(old) - 1": "growth of the total",
         "pandas .median()": "pandas median",
         "SQLite AVG(COALESCE((n - o) / o, 0)), REAL": "SQLite AVG, blanks as 0",
         "SQLite AVG, INTEGER columns": "SQLite AVG, INTEGER columns",
         "DuckDB AVG((new - old) / NULLIF(old, 0))": "DuckDB AVG with NULLIF",
         "pandas ((new - old) / old).mean()": "pandas mean",
         "polars .mean()": "polars mean", "DuckDB AVG((new - old) / old)": "DuckDB AVG, plain"}
TEXT = {"pandas mean": "inf", "polars mean": "NaN", "DuckDB AVG, plain": "NaN"}


def main() -> None:
    head = json.load(open("results.json"))["headline"]
    p = E.portfolio()
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(15, 6.4))
    loss = p[p["kind"] == "loss"]
    x = (loss["new"] - loss["old"]) / 1000
    for name, colour, marker in (("classic", PINK, "o"), ("abs_base", VIOLET, "s")):
        y = E.convention(name, loss["old"], loss["new"]) * 100
        a1.scatter(x, y, s=42, color=colour, marker=marker, alpha=0.85, label=E.CONVENTIONS[name], zorder=3)
    a1.axhline(0, color=MUTED, lw=0.8)
    a1.axvline(0, color=MUTED, lw=0.8)
    lim = float(np.abs(x).max()) * 1.1
    a1.set_xlim(-lim, lim)
    a1.set_ylim(-200, 200)
    a1.text(lim * 0.96, -185, "profit rose,\nreport says it fell", ha="right", va="bottom", fontsize=10, color=INK)
    a1.text(-lim * 0.96, 185, "loss got deeper,\nreport says growth", ha="left", va="top", fontsize=10, color=INK)
    a1.set_xlabel("real change in profit, thousands of dollars", fontsize=10)
    a1.set_ylabel("growth the report prints, %", fontsize=10)
    a1.legend(frameon=False, fontsize=10, loc="lower left")
    a1.set_title(f"{len(loss)} loss-making lines: the usual formula points the wrong way on all of them", loc="left",
                 fontsize=12, color=INK)

    rows = [(short, head[full]) for full, short in SHORT.items()]
    ypos = list(range(len(rows)))[::-1]
    for yy, (name, v) in zip(ypos, rows):
        if v is None:
            a2.text(8, yy, TEXT[name], va="center", fontsize=11, color=INK, fontweight="bold")
        else:
            a2.barh(yy, v * 100, color=VIOLET if yy == ypos[0] else PERI, height=0.62)
            a2.text(v * 100 + 8, yy, f"{v:+.1%}", va="center", fontsize=10.5, color=INK)
    a2.set_yticks(ypos)
    a2.set_yticklabels([r[0] for r in rows], fontsize=10)
    a2.set_xlim(0, 1150)
    a2.set_ylim(-0.6, len(rows) - 0.4)
    a2.set_xlabel("'average growth across product lines', %", fontsize=10)
    a2.set_title("One table of 300 lines, eight headline growth figures", loc="left", fontsize=12, color=INK)
    for ax in (a1, a2):
        for sp in ("top", "right"):
            ax.spines[sp].set_visible(False)
        ax.tick_params(colors=INK)
    fig.text(0.01, 0.01, "Fictional portfolio of 300 product lines. Every reader was run, not modelled.", fontsize=8.5,
             color=MUTED)
    plt.tight_layout(rect=(0, 0.03, 1, 1))
    plt.savefig("growth_audit.png", dpi=150)
    plt.savefig("growth_audit.svg")


if __name__ == "__main__":
    main()
