"""query_cost_guard.png / .svg: left, what each query read against what the plan guard predicted; right, how many of
the 21 queries each guard got wrong, and in which direction."""

from __future__ import annotations

import json

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

INK, MUTED, VIOLET, PERI, SKY, PINK = "#1f2933", "#6b7684", "#5b4bb7", "#9aa5f0", "#7cc4e8", "#d9669a"


def main() -> None:
    r = json.load(open("results.json"))
    q, sc = r["q"], r["score"]
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(14.5, 7), gridspec_kw={"width_ratios": [1.2, 1]})
    names = sorted(q, key=lambda n: q[n]["usd"])
    for i, n in enumerate(names):
        act, est = q[n]["usd"], q[n]["est"]["plan + footers"]
        a1.plot([act, est], [i, i], color=PERI, lw=2, zorder=1)
        a1.scatter(est, i, s=70, facecolors="white", edgecolors=VIOLET, lw=1.6, zorder=2,
                   label="predicted before running" if i == 0 else None)
        a1.scatter(act, i, s=26, color=PINK if q[n]["explodes"] else VIOLET, zorder=3,
                   label=None if q[n]["explodes"] or i > 1 else "really read")
        if q[n]["explodes"]:
            a1.annotate(f"{q[n]['peak_rows'] / 1e6:.1f}M rows inside", (act, i), xytext=(12, 0), va="center",
                        textcoords="offset points", fontsize=8.5, color=PINK)
    b = r["assumptions"]["budget_usd"]
    a1.axvline(b, color=INK, lw=1, ls="--")
    a1.text(b * 1.06, -0.55, f"${b:g} budget", fontsize=8.5, color=INK, va="center")
    a1.set_xscale("log")
    a1.set_xticks([0.01, 0.1, 1, 10], ["$0.01", "$0.10", "$1", "$10"])
    a1.set_yticks(range(len(names)), names, fontsize=8.5)
    a1.set_ylim(-1, len(names) - 0.4)
    a1.set_xlabel("cost per run on the 4 TB table (model)", color=INK)
    a1.set_title("The plan is never more than a cent under; the bill misses the runaways", loc="left", fontsize=11, color=INK)
    a1.legend(frameon=False, fontsize=8.5, loc="lower right", bbox_to_anchor=(1, 0.05))
    left = [0] * len(sc)
    parts = (("missed_over", "over budget, let through", VIOLET, "white"),
             ("missed_explode", "runaway join, let through", PINK, INK), ("refused_ok", "harmless, refused", SKY, INK))
    for key, lab, col, tc in parts:
        v = [len(s[key]) for s in sc.values()]
        a2.barh(range(len(sc)), v, left=left, color=col, label=lab)
        for i, x in enumerate(v):
            if x:
                a2.text(left[i] + x / 2, i, str(x), ha="center", va="center", fontsize=9, color=tc)
        left = [x + y for x, y in zip(left, v)]
    a2.set_yticks(range(len(sc)), list(sc), fontsize=9)
    a2.invert_yaxis()
    a2.set_xlabel("queries judged wrongly, out of 21", color=INK)
    a2.set_title("Style rules miss money; size rules refuse everyone", loc="left", fontsize=11, color=INK)
    a2.legend(frameon=False, fontsize=8.5, loc="upper center", bbox_to_anchor=(0.45, -0.1), ncol=3)
    for ax in (a1, a2):
        for s in ("top", "right"):
            ax.spines[s].set_visible(False)
    fig.text(0.01, 0.01, "Seed 231, fictional events. Bytes counted through a filesystem wrapper on DuckDB, scaled to 4 TB "
             "at $5 per TB. Each guard judged every query before it ran.", fontsize=8, color=MUTED)
    plt.tight_layout(rect=(0, 0.03, 1, 1))
    plt.savefig("query_cost_guard.png", dpi=150)
    plt.savefig("query_cost_guard.svg")


if __name__ == "__main__":
    main()
