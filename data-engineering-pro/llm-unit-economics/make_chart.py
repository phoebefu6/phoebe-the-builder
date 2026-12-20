"""unit_cost.png / .svg: left, price per token against cost per completed task, stacked by where the money goes;
right, which policy is cheapest as the cost of a wrong answer reaching the customer changes."""

from __future__ import annotations

import json

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import Patch  # noqa: E402

plt.rcParams["text.parse_math"] = False  # "$" is money here, not mathtext

INK, MUTED, VIOLET, PERI, PINK, SKY = "#1f2933", "#6b7684", "#5b4bb7", "#9aa5f0", "#d9669a", "#7cc4e8"
MODELS = ["premium-large", "balanced-mid", "fast-small", "budget-nano", "cascade nano>mid>large"]
LINE = {"premium-large": VIOLET, "balanced-mid": PERI, "fast-small": SKY, "budget-nano": PINK,
        "cascade nano>mid>large": INK}


def main() -> None:
    res = json.load(open("results.json"))
    t, lp = res["table"], res["list_price"]
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(15, 6.2), gridspec_kw={"width_ratios": [1.15, 1]})
    names = [m.replace(" nano>mid>large", "\nnano>mid>large") for m in MODELS]
    x = range(len(MODELS))
    tok = [t[m]["tokens"] for m in MODELS]
    hum = [t[m]["human"] for m in MODELS]
    esc = [t[m]["escape"] for m in MODELS]
    a1.bar(x, tok, color=VIOLET, width=0.6)
    a1.bar(x, hum, bottom=tok, color=SKY, width=0.6)
    a1.bar(x, esc, bottom=[a + b for a, b in zip(tok, hum)], color=PINK, width=0.6)
    for i, m in enumerate(MODELS):
        tot = t[m]["total"]
        price = f"${lp[m]:.2f}/Mtok" if m in lp else "mixed"
        a1.text(i, tot + 0.06, f"${tot:.2f} per done task\n{price}", ha="center", fontsize=9.5, color=INK)
    a1.set_xticks(list(x))
    a1.set_xticklabels(names, fontsize=9.5)
    a1.set_ylim(0, max(t[m]["total"] for m in MODELS) * 1.22)
    a1.set_ylabel("$ per completed task", fontsize=10)
    a1.set_title("The model 161x cheaper per token costs 5.9x more per task done", loc="left", fontsize=12, color=INK)
    a1.legend(handles=[Patch(color=VIOLET, label="tokens (all attempts)"), Patch(color=SKY, label="person fixes a flagged task"),
                       Patch(color=PINK, label="wrong answer reached the customer")], frameon=False, fontsize=9,
              loc="upper left")

    sw = res["escape_sweep"]
    xs = sorted(float(k) for k in sw)
    for m in MODELS:
        a2.plot(xs, [sw[str(k)][m] for k in xs], color=LINE[m], lw=2.2 if m in ("premium-large", "cascade nano>mid>large")
                else 1.4, marker="o", ms=4, label=m)
    a2.axvline(15, color=MUTED, ls=":", lw=1)
    a2.text(14.6, a2.get_ylim()[1] * 0.08, "this study's\nassumption", ha="right", fontsize=8.5, color=MUTED)
    a2.set_xlabel("$ cost of one wrong answer reaching the customer", fontsize=10)
    a2.set_ylabel("$ per completed task", fontsize=10)
    a2.set_title("Up to ~$1 an escape the cascade wins; from ~$3 the dear model does", loc="left", fontsize=12,
                 color=INK)
    a2.legend(frameon=False, fontsize=9)
    for ax in (a1, a2):
        for s in ("top", "right"):
            ax.spines[s].set_visible(False)
        ax.tick_params(colors=INK, labelsize=9)
    fig.text(0.01, 0.01, "Fictional workflow, model tiers, prices and accuracies. Validator catches 70% of wrong answers; "
             "2 retries; person $4; escape $15. Seed 235, 20,000 tasks.", fontsize=8.5, color=MUTED)
    plt.tight_layout(rect=(0, 0.03, 1, 1))
    plt.savefig("unit_cost.png", dpi=150)
    plt.savefig("unit_cost.svg")


if __name__ == "__main__":
    main()
