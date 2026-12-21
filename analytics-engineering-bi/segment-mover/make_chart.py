"""scan_audit.png / .svg: left, how often each scan gives the right answer in each world; right, how the answer
depends on the size of the break."""

from __future__ import annotations

import json

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

INK, MUTED, VIOLET, PERI, PINK, SKY = "#1f2933", "#6b7684", "#5b4bb7", "#9aa5f0", "#d9669a", "#7cc4e8"
METHODS = ["pct_change", "raw_z", "bonferroni", "bh", "bh_contribution", "mix_first"]
WORLDS = {"planted": (VIOLET, "one segment broke"), "mix": (PINK, "only the traffic mix changed"),
          "null": (SKY, "nothing changed")}
LINE = {"pct_change": PINK, "raw_z": SKY, "bh": PERI, "bh_contribution": MUTED, "mix_first": VIOLET}


def main() -> None:
    res = json.load(open("results.json"))
    c = res["correct"]
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(15, 6.2), gridspec_kw={"width_ratios": [1.25, 1]})
    w = 0.26
    for j, (world, (col, lab)) in enumerate(WORLDS.items()):
        xs = [i + (j - 1) * w for i in range(len(METHODS))]
        vals = [c[world][m] * 100 for m in METHODS]
        a1.bar(xs, vals, width=w, color=col, label=lab)
        for x, v in zip(xs, vals):
            if v < 0.5:
                a1.text(x, 1.5, "0", ha="center", fontsize=8, color=col)
    a1.set_xticks(range(len(METHODS)))
    a1.set_xticklabels([m.replace("_", "\n") for m in METHODS], fontsize=9.5)
    a1.set_ylim(0, 112)
    a1.set_ylabel("% of 300 fortnights with the right answer", fontsize=10)
    a1.set_title("Every scan blames a segment when only the traffic mix changed", loc="left", fontsize=12, color=INK)
    a1.legend(frameon=False, fontsize=9, loc="upper left", ncol=3)

    sw = res["sweep"]
    xs = sorted(float(k) for k in sw)
    for m, col in LINE.items():
        a2.plot([x * 100 for x in xs], [sw[str(x)][m] * 100 for x in xs], color=col, marker="o", ms=4,
                lw=2.4 if m == "mix_first" else 1.5, label=m)
    a2.axvline(30, color=MUTED, ls=":", lw=1)
    a2.text(31, 5, "this study's\nbreak", fontsize=8.5, color=MUTED)
    a2.set_xlabel("drop in conversion for Android users in Germany (%)", fontsize=10)
    a2.set_ylabel("% naming exactly that slice", fontsize=10)
    a2.set_title("Ranking by contribution gets worse as the break gets bigger", loc="left", fontsize=12, color=INK)
    a2.legend(frameon=False, fontsize=9, loc="upper left")
    for ax in (a1, a2):
        for s in ("top", "right"):
            ax.spines[s].set_visible(False)
        ax.tick_params(colors=INK, labelsize=9)
    fig.text(0.01, 0.01, "Fictional shop: 180 cells, 300,000 visits a week, 107 slices of depth 1-2 scanned. "
             "raw_z is right 88.7% when a segment broke and 2.0% when nothing did. Seed 236.", fontsize=8.5, color=MUTED)
    plt.tight_layout(rect=(0, 0.03, 1, 1))
    plt.savefig("scan_audit.png", dpi=150)
    plt.savefig("scan_audit.svg")


if __name__ == "__main__":
    main()
