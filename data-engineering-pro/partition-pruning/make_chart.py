"""partition_pruning.png / .svg: every query against four readers, coloured by what happened, labelled with files
opened (of 180) and bytes as a share of that reader's full scan. Green = pruned, amber = scanned every file,
red = no error and wrong rows, violet = refused."""

from __future__ import annotations

import json

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import Rectangle  # noqa: E402

INK, MUTED = "#1f2933", "#6b7684"
FILL = {"PRUNED": "#d8efe0", "SCANNED": "#fde8c8", "WRONG": "#f4c4be", "REFUSED": "#e6e0f5", None: "#f4f5f7"}
READERS = ("duckdb", "duckdb-text", "pyarrow", "pandas")
HEAD = {"duckdb": "DuckDB\n(dt read as DATE)", "duckdb-text": "DuckDB\n(dt left as text)",
        "pyarrow": "pyarrow.dataset\n(dt is text)", "pandas": "pandas filters=\n(dt is text)"}


def main() -> None:
    g = json.load(open("results.json"))["grid"]
    rows = list(g)
    fig, ax = plt.subplots(figsize=(13, 8.6))
    for i, q in enumerate(rows):
        y = len(rows) - 1 - i
        for j, rd in enumerate(READERS):
            m = g[q][rd]
            k = None if m is None else m["verdict"]
            lab = ("cannot say it" if m is None else "refused" if k == "REFUSED"
                   else f"{k.lower()}  {m['files']} file{'' if m['files'] == 1 else 's'}  {m['pct_of_full']:g}%"
                   + (f"\n{m['rows']:,} rows, want {g[q]['want_rows']:,}" if k == "WRONG" else ""))
            ax.add_patch(Rectangle((j * 1.25, y), 1.2, 0.9, facecolor=FILL[k], edgecolor="#d5d9de", lw=0.6))
            ax.text(j * 1.25 + 0.6, y + 0.45, lab, ha="center", va="center", fontsize=8.2,
                    color=MUTED if m is None else INK, fontweight="bold" if k == "WRONG" else "normal")
        ax.text(-0.08, y + 0.45, q, ha="right", va="center", fontsize=8.8, color=INK)
    for j, rd in enumerate(READERS):
        ax.text(j * 1.25 + 0.6, len(rows) + 0.1, HEAD[rd], ha="center", va="bottom", fontsize=9.3, color=INK,
                fontweight="bold")
    ax.set_xlim(-3.3, len(READERS) * 1.25)
    ax.set_ylim(-1.2, len(rows) + 1.4)
    ax.axis("off")
    ax.set_title("Same table, same rows wanted: a function on the partition column still prunes; a filter on the "
                 "timestamp column, or dt left as text, does not", loc="left", fontsize=11, color=INK)
    ax.text(-3.3, -0.8, "180 files (90 days x 2 regions). n files = files opened; % = bytes read as a share of that "
            "reader's own full scan. Seed 229, fictional events.", fontsize=8, color=MUTED)
    plt.tight_layout()
    plt.savefig("partition_pruning.png", dpi=150)
    plt.savefig("partition_pruning.svg")


if __name__ == "__main__":
    main()
