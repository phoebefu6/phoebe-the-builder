"""rate_audit.png / .svg: left, the gap of AVG(rate) in three worlds; right, the real Berkeley table under three total
rows. Numbers from results.json and explore.berkeley_totals()."""

from __future__ import annotations

import json

import matplotlib

matplotlib.use("Agg")
import explore as E  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402

INK, MUTED, VIOLET, PERI, PINK, SKY = "#1f2933", "#6b7684", "#5b4bb7", "#9aa5f0", "#d9669a", "#7cc4e8"


def main() -> None:
    res = json.load(open("results.json"))
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(15, 6.2), gridspec_kw={"width_ratios": [1.15, 1]})
    for w, c in zip(E.WORLDS, (PINK, SKY, VIOLET)):
        g = res["gaps"][w]["duck_avg"]
        a1.hist(g, bins=[x / 4 for x in range(-34, 31)], color=c)
        mean = sum(g) / len(g)
        a1.text(mean, 118, f"{w}\nmean {mean:+.2f} pp", ha="center", va="bottom", fontsize=9.5, color=INK)
    a1.axvline(0, color=MUTED, lw=1, ls=":", ymax=0.8)
    a1.set_ylim(0, 145)
    a1.set_xlim(-9.5, 9.5)
    a1.set_xlabel("AVG(rate) minus SUM(orders) / SUM(visits), percentage points", fontsize=10)
    a1.set_ylabel(f"months, out of {res['months']} per world", fontsize=10)
    a1.set_title("The average is wrong only when size and rate are related", loc="left", fontsize=12, color=INK)

    tot = E.berkeley_totals()
    names = ["pooled\nSUM / SUM", "plain average of\n6 departments", "both weighted by\nall applicants"]
    for i, (m, w) in enumerate(tot.values()):
        a2.bar(i - 0.2, m * 100, 0.38, color=PERI, label="men" if i == 0 else None)
        a2.bar(i + 0.2, w * 100, 0.38, color=VIOLET, label="women" if i == 0 else None)
        for x, v in ((i - 0.2, m), (i + 0.2, w)):
            a2.text(x, v * 100 + 0.6, f"{v:.1%}", ha="center", fontsize=9.5, color=INK)
        a2.text(i, 50.5, f"women {(w - m) * 100:+.1f} pp", ha="center", fontsize=10.5, color=INK, fontweight="bold")
    a2.set_xticks(range(3))
    a2.set_xticklabels(names, fontsize=10)
    a2.set_ylim(0, 62)
    a2.set_ylabel("admitted, %", fontsize=10)
    a2.set_title("Berkeley 1973: the choice of total row flips the sign", loc="left", fontsize=12, color=INK)
    a2.legend(frameon=False, fontsize=9.5, loc="upper right", ncol=2)
    for ax in (a1, a2):
        for s in ("top", "right"):
            ax.spines[s].set_visible(False)
        ax.tick_params(colors=INK)
    fig.text(0.01, 0.01, "Left: fictional chain, 40 stores x 30 days, 200 months per world. Right: real counts, 4,526 "
             "applicants (Bickel, Hammel and O'Connell, 1975).", fontsize=8.5, color=MUTED)
    plt.tight_layout(rect=(0, 0.03, 1, 1))
    plt.savefig("rate_audit.png", dpi=150)
    plt.savefig("rate_audit.svg")


if __name__ == "__main__":
    main()
