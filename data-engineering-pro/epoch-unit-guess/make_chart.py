"""epoch_unit_guess.png / .svg: for each guessing rule and true unit, the dates it reads right, wrong or refuses."""

from __future__ import annotations

import datetime as dt
import json

import matplotlib

matplotlib.use("Agg")
import matplotlib.dates as mdates  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402

INK, MUTED = "#1f2933", "#6b7684"
COL = {"right": "#b9dcc3", "wrong": "#c0392b", "refused": "#f2c94c"}
LAB = {"right": "right instant", "wrong": "wrong instant, no error", "refused": "refused, null or left as a number"}


def main(src: str = "results.json", out: str = "epoch_unit_guess") -> None:
    sw = json.load(open(src))["sweep"]
    rows = [(rule, u) for rule in sw for u in sw[rule]]
    fig, axes = plt.subplots(1, 2, figsize=(16, 9.2), sharey=True, gridspec_kw={"width_ratios": [1.25, 1]})
    spans = [(dt.date(1900, 1, 1), dt.date(2200, 1, 1), "true date written, 1900 to 2200"),
             (dt.date(1960, 1, 1), dt.date(1980, 1, 1), "the same, 1960 to 1980")]
    for ax, (lo, hi, lab) in zip(axes, spans):
        for i, (rule, u) in enumerate(rows):
            for a, b, o in sw[rule][u]:
                x0 = mdates.date2num(dt.date.fromisoformat(a))
                x1 = mdates.date2num(dt.date.fromisoformat(b)) + 1
                ax.barh(i, x1 - x0, left=x0, height=0.78, color=COL[o], linewidth=0)
        for k in range(4, len(rows), 4):
            ax.axhline(k - 0.5, color="white", linewidth=5)
        ax.set_xlim(mdates.date2num(lo), mdates.date2num(hi))
        ax.xaxis.set_major_locator(mdates.YearLocator(50 if hi.year - lo.year > 100 else 5))
        ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
        ax.set_xlabel(lab, fontsize=10, color=MUTED)
        ax.tick_params(axis="x", labelsize=9, colors=INK)
        ax.tick_params(axis="y", length=0)
        for sp in ax.spines.values():
            sp.set_visible(False)
    axes[0].set_ylim(len(rows) - 0.5, -0.5)
    axes[0].set_yticks(range(len(rows)), [f"{rule}  -  written as {u}" if u == "s" else f"written as {u}"
                                           for rule, u in rows], fontsize=9, color=INK)
    h = [plt.Rectangle((0, 0), 1, 1, color=COL[k]) for k in COL]
    fig.legend(h, [LAB[k] for k in COL], loc="lower left", ncol=3, frameon=False, fontsize=10, bbox_to_anchor=(0.01, 0.0))
    fig.suptitle("The timestamp says 1970: where each unit-guessing rule reads an epoch integer wrong",
                 x=0.01, ha="left", fontsize=14, color=INK, weight="bold")
    fig.text(0.01, 0.945, "Every day from 1900 to 2200, written as epoch s, ms, us and ns, read back by eight rules. "
             "Red is a different instant returned with no error; it clusters around 1970.", fontsize=10, color=MUTED)
    plt.tight_layout(rect=(0, 0.04, 1, 0.94))
    plt.savefig(f"{out}.png", dpi=150, facecolor="white")
    plt.savefig(f"{out}.svg", facecolor="white")


if __name__ == "__main__":
    main()
