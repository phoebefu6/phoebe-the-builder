"""week_audit.png / .svg: left, one flat shop charted by week through three readers; right, month totals from a weekly
table under two week starts against the totals by day. Left is computed from explore.py, right from results.json."""

from __future__ import annotations

import datetime as dt
import json

import matplotlib
import matplotlib.dates

matplotlib.use("Agg")
import explore as E  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402

INK, MUTED, VIOLET, PERI, PINK, SKY = "#1f2933", "#6b7684", "#5b4bb7", "#9aa5f0", "#d9669a", "#7cc4e8"
LEFT = [("duck_trunc", "DuckDB date_trunc('week')", VIOLET), ("python_U", "strftime('%Y-%U')", PINK),
        ("duck_year_week", "year(d), week(d)", SKY)]


def main() -> None:
    months = json.load(open("results.json"))["months"]
    dates = E.date_range(dt.date(2026, 11, 1), dt.date(2027, 2, 28))
    labels, s = E.week_labels(dates), E.shop(dates)
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(15, 6.4))
    lo, hi = dt.date(2026, 12, 6), dt.date(2027, 1, 24)
    for row, (k, name, colour) in enumerate(LEFT):
        g = {lab: v for lab, v in E.groups(labels[k]).items() if lo <= dates[v[0]] <= hi}
        order = sorted(g, key=lambda lab: g[lab][0])  # in date order, as the chart's author intended
        x = [dates[g[lab][0]] for lab in order]
        y = [s.iloc[g[lab]].sum() / 1000 for lab in order]
        a1.plot(x, y, "o-", color=colour, lw=2, label=name, zorder=3 - row)
        for xi, yi, lab in zip(x, y, order):
            if len(g[lab]) < 7:
                a1.annotate(f"{len(g[lab])} days", (xi, yi), textcoords="offset points", fontsize=9.5, color=INK,
                            xytext=(10, -12) if row == 1 else (-10, 4), ha="left" if row == 1 else "right",
                            bbox={"facecolor": "white", "edgecolor": "none", "pad": 1})
    a1.xaxis.set_major_formatter(matplotlib.dates.DateFormatter("%d %b"))
    a1.set_ylim(0, 95)
    a1.set_xlabel("first day of each week bucket, December 2026 to January 2027", fontsize=10)
    a1.set_ylabel("weekly revenue, thousands", fontsize=10)
    a1.legend(frameon=False, fontsize=10, loc="lower left")
    a1.set_title("A shop that never changes, charted by week through three readers", loc="left", fontsize=12, color=INK)

    idx = [i for i, m in enumerate(months["months"]) if m.startswith("2026")]
    x = range(len(idx))
    for key, name, colour, style in (("truth", "totals by day", INK, "o-"), ("start_0", "weekly table, Monday weeks", VIOLET, "s--"),
                                     ("start_6", "weekly table, Sunday weeks", PINK, "^--")):
        a2.plot(x, [months[key][i] / 1000 for i in idx], style, color=colour, lw=1.8, label=name)
    a2.set_xticks(list(x))
    a2.set_xticklabels([months["months"][i][5:] for i in idx], fontsize=10)
    a2.set_ylim(0, 420)
    a2.set_xlabel("month of 2026; each week filed under the month of its first day", fontsize=10)
    a2.set_ylabel("month revenue, thousands", fontsize=10)
    a2.legend(frameon=False, fontsize=10, loc="lower left")
    a2.set_title("Month totals from a weekly table move when the week start does", loc="left", fontsize=12, color=INK)
    for ax in (a1, a2):
        for sp in ("top", "right"):
            ax.spines[sp].set_visible(False)
        ax.tick_params(colors=INK)
    fig.text(0.01, 0.01, "Fictional shop with the same sales every week. Every reader was run, not modelled.",
             fontsize=8.5, color=MUTED)
    plt.tight_layout(rect=(0, 0.03, 1, 1))
    plt.savefig("week_audit.png", dpi=150)
    plt.savefig("week_audit.svg")


if __name__ == "__main__":
    main()
