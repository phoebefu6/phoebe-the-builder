"""tie_audit.png / .svg: left, how often each 'top 10' changes when the same rows are reloaded in another order, with
rows returned; right, what paging a tied leaderboard with LIMIT/OFFSET actually shows. Numbers from evidence.txt."""

from __future__ import annotations

import json
import re

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

INK, MUTED, VIOLET, PERI, PINK, SKY = "#1f2933", "#6b7684", "#5b4bb7", "#9aa5f0", "#d9669a", "#7cc4e8"
SHORT = {
    "duck_limit": "DuckDB LIMIT 10",
    "duck_row_number": "ROW_NUMBER() <= 10",
    "sqlite_limit": "SQLite LIMIT 10",
    "pandas_nlargest": "pandas nlargest(10)",
    "pandas_head": "pandas sort().head(10)",
    "duck_rank": "RANK() <= 10",
    "duck_dense_rank": "DENSE_RANK() <= 10",
    "duck_tiebreak": "LIMIT 10 + tiebreak",
}


def main() -> None:
    res = json.load(open("results.json"))
    months = res["months"]
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(15, 6.2), gridspec_kw={"width_ratios": [1.3, 1]})
    keys = list(SHORT)
    vals = [res["moved"][k] / months * 100 for k in keys]
    rows = [sum(res["rows"][k]) / months for k in keys]
    cols = [PINK if v > 0 else (VIOLET if k == "duck_tiebreak" else PERI) for k, v in zip(keys, vals)]
    ys = list(range(len(keys)))[::-1]
    a1.barh(ys, vals, color=cols, height=0.62)
    for y, v, r in zip(ys, vals, rows):
        a1.text(max(v, 0) + 1.5, y, f"{v:.0f}% of months  |  {r:.1f} rows on average", va="center", fontsize=9.5,
                color=INK)
    a1.set_yticks(ys)
    a1.set_yticklabels([SHORT[k] for k in keys], fontsize=10)
    a1.set_xlim(0, 150)
    a1.set_xlabel(f"% of {months} months whose bonus list changed when the same rows were reloaded in another order",
                  fontsize=9.5)
    a1.set_title("Five readers return 10 rows; which 10 depends on row order", loc="left", fontsize=12, color=INK)

    ev = open("evidence.txt").read().split("\n6. ")[1]
    labels, distinct, dup = [], [], []
    for line in ev.splitlines()[1:5]:
        m = re.match(r"threads=(\d+)\s+tiebreak=(\w+)\s+shown (\d+), distinct (\d+), duplicates (\d+)", line)
        if m:
            labels.append(f"threads={m.group(1)}\ntiebreak {m.group(2)}")
            distinct.append(int(m.group(4)))
            dup.append(int(m.group(5)))
    xs = range(len(labels))
    a2.bar(xs, distinct, color=VIOLET, label="different rows shown", width=0.6)
    a2.bar(xs, dup, bottom=distinct, color=PINK, label="the same row shown again", width=0.6)
    for x, d, u in zip(xs, distinct, dup):
        if u:
            a2.text(x, d + u / 2, f"{u} repeats", ha="center", va="center", fontsize=9, color="white")
    a2.set_xticks(list(xs))
    a2.set_xticklabels(labels, fontsize=9.5)
    a2.set_ylabel("rows across 20 pages of 100", fontsize=10)
    a2.set_ylim(0, 2300)
    a2.set_title("Paging a tied leaderboard repeats rows, even on one thread", loc="left", fontsize=12, color=INK)
    a2.legend(frameon=False, fontsize=9, loc="upper center", ncol=2)
    for ax in (a1, a2):
        for s in ("top", "right"):
            ax.spines[s].set_visible(False)
        ax.tick_params(colors=INK, labelsize=9)
    fig.text(0.01, 0.01, "Fictional sales team: 200 reps, deals ~ Poisson(12). Right: 1,000,000 rows with 1,000 score "
             "levels in DuckDB. Every answer is what DuckDB, SQLite or pandas returned.", fontsize=8.5, color=MUTED)
    plt.tight_layout(rect=(0, 0.03, 1, 1))
    plt.savefig("tie_audit.png", dpi=150)
    plt.savefig("tie_audit.svg")


if __name__ == "__main__":
    main()
