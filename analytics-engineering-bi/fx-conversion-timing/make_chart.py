"""fx_timing.png / .svg: left, each convention's monthly gap to the invoice-date rate; right, full-year 2025 as a
dashboard converting at today's rate shows it on each day of 2026. Computed from results.json."""

from __future__ import annotations

import json

import matplotlib

matplotlib.use("Agg")
import matplotlib.dates as mdates  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

INK, MUTED, VIOLET, PERI, PINK, SKY = "#1f2933", "#6b7684", "#5b4bb7", "#9aa5f0", "#d9669a", "#7cc4e8"
SERIES = [("avg", "monthly average rate", PERI), ("month_end", "month-end rate", VIOLET),
          ("prior_month_end", "prior month-end rate", SKY), ("payment", "rate on the payment date", PINK)]


def main() -> None:
    res = json.load(open("results.json"))
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(15, 6.4))
    months = pd.to_datetime(res["months"])
    spot = np.array(res["table"]["spot"])
    for key, label, colour in SERIES:
        gap = (np.array(res["table"][key]) / spot - 1) * 100
        a1.plot(months, gap, color=colour, lw=2.2 if key != "avg" else 1.6, marker="o", ms=3.5,
                label=f"{label} (mean gap {np.abs(gap).mean():.2f}%)")
    a1.axhline(0, color=MUTED, lw=0.8)
    a1.set_ylim(-5.2, 1.9)
    a1.set_ylabel("gap to the invoice-date rate, % of the month's revenue", fontsize=10)
    a1.xaxis.set_major_formatter(mdates.DateFormatter("%b %y"))
    a1.legend(frameon=False, fontsize=10, loc="lower left")
    a1.set_title("One ledger, five revenue figures every month", loc="left", fontsize=12, color=INK)

    days = pd.to_datetime(res["latest"]["days"])
    y = np.array(res["latest"]["y2025"]) / 1e6
    a2.plot(days, y, color=VIOLET, lw=1.8)
    a2.axhline(y[0], color=MUTED, lw=0.8, ls="--")
    a2.text(days[-1], y[0] + 0.012, f"as read on 31 Dec 2025: {y[0]:.2f}m", ha="right", fontsize=10, color=INK)
    lo = int(np.argmin(y))
    a2.annotate(f"lowest reading: {y[lo]:.2f}m ({y[lo] / y[0] - 1:+.2%})", (days[lo], y[lo]),
                (days[lo], y[lo] - 0.09), ha="center", fontsize=10, color=INK,
                arrowprops={"arrowstyle": "-", "color": MUTED, "lw": 0.8})
    a2.set_ylim(y.min() - 0.16, y.max() + 0.08)
    a2.set_ylabel("full-year 2025 revenue, USD millions", fontsize=10)
    a2.set_xlabel("day in 2026 on which the dashboard is opened", fontsize=10)
    a2.xaxis.set_major_formatter(mdates.DateFormatter("%b %y"))
    a2.set_title("A closed year keeps moving when history is converted at today's rate", loc="left", fontsize=12,
                 color=INK)
    for ax in (a1, a2):
        for sp in ("top", "right"):
            ax.spines[sp].set_visible(False)
        ax.tick_params(colors=INK)
    fig.text(0.01, 0.01, "Fictional ledger, exactly flat in local currency. Rates are simulated (seeded random walk, "
             "assumed 7% to 10% yearly volatility), not market data.", fontsize=8.5, color=MUTED)
    plt.tight_layout(rect=(0, 0.03, 1, 1))
    plt.savefig("fx_timing.png", dpi=150)
    plt.savefig("fx_timing.svg")


if __name__ == "__main__":
    main()
