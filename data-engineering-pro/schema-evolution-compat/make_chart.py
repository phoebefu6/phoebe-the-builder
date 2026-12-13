"""schema_evolution_compat.png / .svg: every (change, direction) against four real readers, beside the Day 98 registry
verdict. Red = no error and rows wrong; amber = refused data that had to be refused; violet = refused readable data."""

from __future__ import annotations

import json

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import Rectangle  # noqa: E402

INK, MUTED = "#1f2933", "#6b7684"
FILL = {"EXACT": "#d8efe0", "REFUSED": "#fde8c8", "NEEDLESS": "#e6e0f5", "SILENT": "#f4c4be",
        "safe": "#ffffff", "break": "#eef0f3"}
FORMATS = ("avro", "parquet", "json", "protobuf")


def main() -> None:
    g = json.load(open("results.json"))["grid"]
    rows = [(c, d) for c in g for d in ("backward", "forward")]
    fig, ax = plt.subplots(figsize=(12.5, 11))
    cols = ["Day 98 registry"] + list(FORMATS)
    for i, (c, d) in enumerate(rows):
        y = len(rows) - 1 - i
        said = g[c]["registry"][d]
        cells = [(said, said)] + [(g[c][d][f]["outcome"], g[c][d][f]["outcome"].lower()
                                   + (f" ({g[c][d][f]['wrong']:,})" if g[c][d][f]["wrong"] else "")) for f in FORMATS]
        missed = said == "safe" and any(g[c][d][f]["outcome"] != "EXACT" for f in FORMATS)
        for j, (k, lab) in enumerate(cells):
            ax.add_patch(Rectangle((j, y), 0.96, 0.9, facecolor=FILL[k], edgecolor="#c0392b" if (missed and j == 0)
                                   else "#d5d9de", lw=2 if (missed and j == 0) else 0.6))
            ax.text(j + 0.48, y + 0.45, lab, ha="center", va="center", fontsize=8.5,
                    color=INK, fontweight="bold" if k == "SILENT" else "normal")
        ax.text(-0.08, y + 0.45, f"{c}  ·  {d}", ha="right", va="center", fontsize=8.8, color=INK)
    for j, c in enumerate(cols):
        ax.text(j + 0.48, len(rows) + 0.25, c, ha="center", va="bottom", fontsize=9.5, color=INK, fontweight="bold")
    ax.set_xlim(-3.2, len(cols))
    ax.set_ylim(-1.6, len(rows) + 1.4)
    ax.axis("off")
    ax.set_title("One schema change, four real readers: the registry said 'safe' for 12 reads; 7 of them went wrong "
                 "somewhere (red frame)", loc="left", fontsize=11, color=INK)
    ax.text(-3.2, -1.1, "backward = new consumer reads old data; forward = old consumer reads new data.  silent (n) = "
            "no error, n of 1,000 rows wrong.  needless = refused rows it could have read.  Seed 228, fictional orders.",
            fontsize=8, color=MUTED)
    plt.tight_layout()
    plt.savefig("schema_evolution_compat.png", dpi=150)
    plt.savefig("schema_evolution_compat.svg")


if __name__ == "__main__":
    main()
