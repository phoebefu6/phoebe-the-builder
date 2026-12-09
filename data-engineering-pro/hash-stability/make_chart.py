"""hash_stability.png / .svg: per recipe, how many of 1,000 re-delivered rows come back with a new dedupe key."""

from __future__ import annotations

import json

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.colors import LinearSegmentedColormap  # noqa: E402

INK, MUTED = "#1f2933", "#6b7684"
CMAP = LinearSegmentedColormap.from_list("dup", ["#b9dcc3", "#f2c94c", "#c0392b"])


def main(src: str = "results.json", out: str = "hash_stability") -> None:
    res = json.load(open(src))
    m = res["main"]
    names = list(m["redelivery"])
    cols = [c for c in m["redelivery"][names[0]] if c != "distinct keys on day 1"]
    lang = m["languages"]["agree"] if m["languages"] else {}
    n_lang = m["languages"]["rows"] if m["languages"] else 0
    heads = ["new process,\nnothing else changed"] + ["new process +\n" + c.replace(" (NFD)", "\n(NFD)") for c in cols[1:]]
    heads += ["hash seed pinned to 0,\nnothing else changed"]
    fig, ax = plt.subplots(figsize=(15, 7.6))
    for i, name in enumerate(names):
        vals = [m["redelivery"][name][c] for c in cols] + [m["pinned"][name][cols[0]]]
        for j, v in enumerate(vals):
            ax.add_patch(plt.Rectangle((j, i), 0.96, 0.9, color=CMAP(v / 1000) if isinstance(v, int) else "#e5e7eb"))
            ax.text(j + 0.48, i + 0.45, f"{v:,}" if isinstance(v, int) else "error", ha="center", va="center",
                    fontsize=12, color="white" if isinstance(v, int) and v > 700 else INK, weight="bold")
        j = len(vals) + 0.25
        if name in lang:
            miss = n_lang - lang[name]
            ax.add_patch(plt.Rectangle((j, i), 0.96, 0.9, color=CMAP(miss / n_lang)))
            ax.text(j + 0.48, i + 0.45, f"{miss:,}", ha="center", va="center", fontsize=12,
                    color="white" if miss / n_lang > 0.7 else INK, weight="bold")
        else:
            ax.text(j + 0.48, i + 0.45, "Python only", ha="center", va="center", fontsize=9, color=MUTED)
    for j, h in enumerate(heads):
        ax.text(j + 0.48, -0.12, h, ha="center", va="bottom", fontsize=9.5, color=INK)
    ax.text(len(heads) + 0.73, -0.12, f"same recipe in Node:\nkeys that disagree, of {n_lang:,}", ha="center", va="bottom",
            fontsize=9.5, color=INK)
    ax.set_xlim(0, len(heads) + 1.25)
    ax.set_ylim(len(names), -0.95)
    ax.set_yticks([i + 0.45 for i in range(len(names))], names, fontsize=10.5, color=INK)
    ax.set_xticks([])
    ax.tick_params(axis="y", length=0)
    for sp in ax.spines.values():
        sp.set_visible(False)
    fig.suptitle("The dedupe key changed between runs: re-delivered rows that get a new key, of 1,000",
                 x=0.01, ha="left", fontsize=14, color=INK, weight="bold")
    fig.text(0.01, 0.925, "3,000 fictional orders keyed on day 1; the last 1,000 arrive again on day 2 in a new process. "
             "Every row with a new key is inserted as a duplicate. Zero is the right answer.", fontsize=10, color=MUTED)
    plt.tight_layout(rect=(0, 0, 1, 0.92))
    plt.savefig(f"{out}.png", dpi=150, facecolor="white")
    plt.savefig(f"{out}.svg", facecolor="white")


if __name__ == "__main__":
    main()
