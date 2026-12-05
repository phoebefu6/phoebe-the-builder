"""sql_identifier_quoting.png / .svg: for one 300-table warehouse, each engine x query style split into columns
read correctly, silently wrong, refused, and columns lost because the CREATE TABLE was refused."""

from __future__ import annotations

import json

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

INK, MUTED = "#1f2933", "#6b7684"
COLS = {"ok": "#7fb38f", "wrong": "#c0392b", "error": "#f2c94c", "lost": "#cfd6de"}
SHORT = {"as declared, unquoted": "unquoted, as declared", "lower-case, unquoted": "unquoted, lower-case",
         "as declared, quoted": "quoted, as declared"}


def main() -> None:
    r = json.load(open("results.json"))
    sc, total = r["scored"], r["meta"]["cols"]
    engs = list(sc)
    qs = list(next(iter(sc.values()))["queries"])
    fig, axes = plt.subplots(1, len(qs), figsize=(15, 5.6), sharey=True)
    for ax, q in zip(axes, qs):
        for i, e in enumerate(engs):
            v = sc[e]["queries"][q]
            parts = [("ok", v["ok"]), ("wrong", v["wrong"]), ("error", v["error"]), ("lost", total - sc[e]["cols"])]
            left = 0
            for k, n in parts:
                ax.barh(i, n, left=left, color=COLS[k], label=k if (i == 0 and q == qs[0]) else None)
                if k in ("wrong", "error") and n >= 80:
                    ax.text(left + n / 2, i, str(n), ha="center", va="center", fontsize=8.5,
                            color="white" if k == "wrong" else INK)
                left += n
            ax.text(v["ok"] - 15, i, str(v["ok"]), ha="right", va="center", fontsize=8.5, color=INK)
        ax.set_title(f"SELECT <column> {SHORT[q]}", loc="left", fontsize=10, color=INK)
        ax.set_xlim(0, total)
        for s in ("top", "right"):
            ax.spines[s].set_visible(False)
    axes[0].set_yticks(range(len(engs)), engs, fontsize=9.5)
    axes[0].invert_yaxis()
    labels = {"ok": "its own value", "wrong": "another value, no error", "error": "refused",
              "lost": "table refused at CREATE"}
    h = [plt.Rectangle((0, 0), 1, 1, color=COLS[k]) for k in labels]
    fig.legend(h, list(labels.values()), loc="lower left", ncol=4, frameon=False, fontsize=9, bbox_to_anchor=(0.08, 0))
    fig.suptitle(f"The column name broke the query: one DDL, {r['meta']['tables']} tables, {total:,} columns, "
                 "five engines", x=0.01, ha="left", fontsize=14, color=INK, weight="bold")
    plt.tight_layout(rect=(0, 0.06, 1, 1))
    plt.savefig("sql_identifier_quoting.png", dpi=150, facecolor="white")
    plt.savefig("sql_identifier_quoting.svg", facecolor="white")


if __name__ == "__main__":
    main()
