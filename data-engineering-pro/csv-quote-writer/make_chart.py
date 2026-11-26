"""quoting.png / quoting.svg: left, values that come back exactly per writer x reader; right, what pandas read_csv
makes of the 2,000-row ticket export from each writer."""

from __future__ import annotations

import json

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

INK, MUTED = "#1f2933", "#6b7684"
READER = "pandas read_csv"


def main() -> None:
    res = json.load(open("results.json"))["study"]
    m, fd, n = res["matrix"], res["feed"], res["n_rows"]
    writers, readers = list(m), list(next(iter(m.values())))
    nfx = len(next(iter(next(iter(m.values())).values())))
    grid = np.array([[sum(v == "ok" for v in m[w][r].values()) for r in readers] for w in writers])
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(14, 6), gridspec_kw={"width_ratios": [1.25, 1]})
    a1.imshow(grid, cmap="RdYlGn", vmin=0, vmax=nfx, aspect="auto")
    for i in range(len(writers)):
        for j in range(len(readers)):
            a1.text(j, i, f"{grid[i, j]}/{nfx}", ha="center", va="center", fontsize=9,
                    color="white" if grid[i, j] <= 2 or grid[i, j] == nfx else INK)
    a1.set_xticks(range(len(readers)), [r.replace(" ", "\n") for r in readers], fontsize=8.5)
    a1.xaxis.tick_top()
    a1.set_yticks(range(len(writers)), writers, fontsize=9)
    a1.tick_params(length=0)
    for s in a1.spines.values():
        s.set_visible(False)
    a1.set_title("Awkward values that survive write -> read (writer down, reader across)", loc="left",
                 fontsize=10, color=INK, pad=36)
    vals, cols, labs = [], [], []
    for w in writers:
        v = fd[w][READER]
        vals.append(v["intact"] if not v["raised"] else n * 0.12)
        if v["raised"]:
            cols.append("#f2c94c")
            labs.append(f"refused ({v['raised']})")
        else:
            cols.append("#7fb38f" if v["intact"] >= fd["csv module"][READER]["intact"] else "#c0392b")
            labs.append(f"{v['rows']:,} rows, {v['intact']:,} intact")
    a2.barh(range(len(writers)), vals, color=cols, height=0.7)
    for i, lab in enumerate(labs):
        a2.text(vals[i] + 20, i, lab, va="center", fontsize=8, color=INK)
    a2.set_ylim(len(writers) - 0.5, -0.5)
    a2.set_yticks([])
    a2.set_xlim(0, n * 1.5)
    a2.set_xlabel(f"rows intact of {n:,} after {READER}", fontsize=8.5, color=MUTED)
    for s in ("top", "right", "left"):
        a2.spines[s].set_visible(False)
    a2.set_title(f"Ticket export, {n:,} rows: right row count, wrong notes", loc="left", fontsize=10, color=INK,
                 pad=36)
    fig.text(0.01, 0.015, "green = as good as the csv module writer   red = row count fine, more notes changed   "
             "yellow = refused.  The 49-53 rows every writer loses are empty-vs-null. All data fictional, seeded "
             "Generator(216).", fontsize=8, color=MUTED)
    fig.suptitle("Our export broke their importer: 9 CSV writers x 6 readers", x=0.01, ha="left", fontsize=12,
                 color=INK)
    plt.tight_layout(rect=(0, 0.035, 1, 0.97))
    plt.savefig("quoting.png", dpi=150)
    plt.savefig("quoting.svg")
    print("wrote quoting.png / quoting.svg")


if __name__ == "__main__":
    main()
