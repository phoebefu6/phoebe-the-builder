"""pipeline_cost.png / .svg: left, how well each unit metric ranks pipelines by the money their fix would save; right,
each pipeline's 30-day bill split into real work and warehouse minimum, with the saving marked."""

from __future__ import annotations

import json

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

INK, MUTED, VIOLET, PERI, PINK, SKY = "#1f2933", "#6b7684", "#5b4bb7", "#9aa5f0", "#d9669a", "#7cc4e8"


def main() -> None:
    res = json.load(open("results.json"))
    score, rows, shared = res["score"], res["rows"], res["shared"]
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(15, 6.2), gridspec_kw={"width_ratios": [1, 1.25]})

    ms = sorted(score, key=lambda k: score[k]["rho"])
    vals = [score[k]["rho"] for k in ms]
    a1.barh(ms, vals, color=[VIOLET if v > 0.8 else PERI if v > 0.5 else PINK for v in vals], height=0.6)
    for i, k in enumerate(ms):
        a1.text(max(vals[i], 0) + 0.02, i, f"{vals[i]:.2f}  calls '{score[k]['names']}' dearest", va="center",
                fontsize=9.5, color=INK)
    a1.set_xlim(0, 1.75)
    a1.set_xticks([0, 0.25, 0.5, 0.75, 1.0])
    a1.set_xlabel("rank agreement with the money a fix would save (Spearman, 1 = same order)", color=INK)
    a1.set_title("Cost per row loaded ranks the full rebuild cheapest of eight", loc="left", fontsize=12, color=INK)
    a1.tick_params(axis="y", labelsize=10)
    for s in ("top", "right"):
        a1.spines[s].set_visible(False)

    names = sorted(rows, key=lambda n: rows[n]["m"]["total cost"])
    work = [shared[n]["m"]["total cost"] for n in names]
    idle = [rows[n]["m"]["total cost"] - shared[n]["m"]["total cost"] for n in names]
    a2.barh(names, work, color=VIOLET, height=0.6, label="real work")
    a2.barh(names, idle, left=work, color=SKY, height=0.6, label="minimum billing + idle tail")
    for i, n in enumerate(names):
        sv = rows[n]["saved"]
        a2.text(rows[n]["m"]["total cost"] + 6, i, f"save ${sv:,.0f}: {rows[n]['fix']}" if sv > 0.5 else "nothing to fix",
                va="center", fontsize=9, color=PINK if sv > 0.5 else MUTED)
    a2.set_xlim(0, 900)
    a2.set_xlabel("USD, last 30 days, modelled", color=INK)
    a2.set_title("300 rows a day is the dearest pipeline, and 94% of it is waiting", loc="left", fontsize=12, color=INK)
    a2.legend(frameon=False, fontsize=9, loc="lower right")
    a2.tick_params(axis="y", labelsize=10)
    for s in ("top", "right"):
        a2.spines[s].set_visible(False)
    fig.text(0.01, 0.01, "Fictional pipelines, 180 days simulated, smallest warehouse at $3 a credit, 60 s minimum and 60 s "
             "auto-suspend. Money is a model on simulated run times; see ASSUMPTIONS in explore.py.", fontsize=8.5, color=MUTED)
    plt.tight_layout(rect=(0, 0.04, 1, 1))
    plt.savefig("pipeline_cost.png", dpi=150)
    plt.savefig("pipeline_cost.svg")


if __name__ == "__main__":
    main()
