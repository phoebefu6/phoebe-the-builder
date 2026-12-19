"""roi_case.png / .svg: left, the value case from headline to hostile against the team's cost; right, the assumptions
that carry it, coloured by the evidence behind them."""

from __future__ import annotations

import json

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import Patch  # noqa: E402

INK, MUTED, VIOLET, PERI, PINK, SKY = "#1f2933", "#6b7684", "#5b4bb7", "#9aa5f0", "#d9669a", "#7cc4e8"
GRADE = {"measured": VIOLET, "experiment": PERI, "benchmark": SKY, "opinion": PINK}


def main() -> None:
    res = json.load(open("results.json"))
    cost, st = res["cost"], res["stances"]
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(15, 6.2), gridspec_kw={"width_ratios": [1, 1.2]})

    labels = ["headline\n(sum of claims)", "after overlap\ncap", "evidence floor\n(opinions at low)", "hostile\n(all at low)"]
    vals = [sum(res["raw"].values()), st["point"], st["floor"], st["hostile"]]
    cols = [MUTED if v >= cost else PINK for v in vals]
    a1.bar(labels, [v / 1e6 for v in vals], color=cols, width=0.6)
    a1.axhline(cost / 1e6, color=INK, lw=1.2, ls="--")
    a1.text(3.35, cost / 1e6 + 0.12, f"team cost ${cost / 1e6:.1f}M", ha="right", fontsize=9.5, color=INK)
    for i, v in enumerate(vals):
        a1.text(i, v / 1e6 + 0.12, f"${v / 1e6:.2f}M\n{v / cost:.2f}x", ha="center", fontsize=10, color=INK)
    a1.set_ylim(0, max(vals) / 1e6 * 1.22)
    a1.set_ylabel("annual value, USD millions (fictional)", color=INK)
    a1.set_title("3.0x on the slide, 0.54x once opinions are at the CFO's low", loc="left", fontsize=12, color=INK)
    a1.tick_params(axis="x", labelsize=9.5)

    t = res["tornado"][:10][::-1]
    a2.barh([d["key"] for d in t], [d["drop"] / 1e6 for d in t], color=[GRADE[d["ev"]] for d in t], height=0.6)
    for i, d in enumerate(t):
        a2.text(d["drop"] / 1e6 + 0.03, i, f"${d['drop'] / 1e6:.2f}M  {d['ini']}", va="center", fontsize=9, color=INK)
    a2.set_xlim(0, max(d["drop"] for d in t) / 1e6 * 1.6)
    a2.set_xlabel("value lost when this one assumption is set to the CFO's low, USD millions", color=INK)
    n_op = sum(d["ev"] == "opinion" for d in t)
    a2.set_title(f"{n_op} of the {len(t)} rows that move the case most are opinions", loc="left", fontsize=12, color=INK)
    a2.legend(handles=[Patch(color=c, label=g) for g, c in GRADE.items()], frameon=False, fontsize=9,
              loc="lower right", title="evidence behind the row", title_fontsize=9)
    for ax in (a1, a2):
        for s in ("top", "right"):
            ax.spines[s].set_visible(False)
    plt.tight_layout()
    fig.savefig("roi_case.png", dpi=150)
    fig.savefig("roi_case.svg")
    print("wrote roi_case.png / roi_case.svg")


if __name__ == "__main__":
    main()
