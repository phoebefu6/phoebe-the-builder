"""path_joiner.png / path_joiner.svg: left, where each joiner sends the twelve names; right, hostile names each
containment guard lets out of the upload folder (2,000-name stream), by kind."""

from __future__ import annotations

import json

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.colors import ListedColormap  # noqa: E402

INK, MUTED = "#1f2933", "#6b7684"
CODE = {"inside": 0, "base": 0, "refused": 1, "escapes": 2}
COLS = ["#7fb38f", "#f2c94c", "#c0392b"]
KIND_COLS = ["#2b6cb0", "#4a90c2", "#8fbcd9", "#e8a33d", "#c0392b"]


def main() -> None:
    res = json.load(open("results.json"))["study"]
    jm, g = res["joiners"], res["guards"]
    names, js = list(jm), list(next(iter(jm.values())))
    grid = [[CODE[jm[f][j]["where"]] for j in js] for f in names]
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(15, 7.6), gridspec_kw={"width_ratios": [1.25, 1]})
    a1.imshow(grid, cmap=ListedColormap(COLS), vmin=0, vmax=2, aspect="auto")
    for i, f in enumerate(names):
        for j, x in enumerate(js):
            w = jm[f][x]["where"]
            a1.text(j, i, w[0].upper(), ha="center", va="center", fontsize=9,
                    color="white" if w == "escapes" else INK)
    a1.set_xticks(range(len(js)), js, fontsize=8, rotation=35, ha="left", rotation_mode="anchor")
    a1.xaxis.tick_top()
    a1.set_yticks(range(len(names)), names, fontsize=9)
    a1.tick_params(length=0)
    for s in a1.spines.values():
        s.set_visible(False)
    a1.set_title("join('/srv/uploads', name):  I inside   B the folder   E escapes   R refused",
                 loc="left", fontsize=9.5, color=INK, pad=120)

    kinds = ["absolute", "traversal", "traversal after folder", "sibling prefix", "symlink"]
    guards = list(g["guards"])
    left = [0] * len(guards)
    for k, c in zip(kinds, KIND_COLS):
        vals = [min(g["guards"][x][k]["accepted"], g["truth"][k]["n"] - g["truth"][k]["inside"]) for x in guards]
        a2.barh(range(len(guards)), vals, left=left, color=c, label=k)
        left = [a + b for a, b in zip(left, vals)]
    for i, v in enumerate(left):
        a2.text(v + 4, i, str(v), va="center", fontsize=9, color=INK)
    a2.set_yticks(range(len(guards)), guards, fontsize=9)
    a2.invert_yaxis()
    a2.set_xlabel("hostile names accepted that the OS opens outside the folder", fontsize=9, color=MUTED)
    a2.legend(fontsize=8, frameon=False, loc="lower right")
    for s in ("top", "right"):
        a2.spines[s].set_visible(False)
    a2.set_title(f"{res['n']:,} upload names, {sum(g['truth'][k]['n'] for k in kinds)} hostile: "
                 "only resolve() follows the symlink", loc="left", fontsize=9.5, color=INK)
    fig.suptitle("The path escaped the directory", x=0.01, ha="left", fontsize=14, color=INK, weight="bold")
    plt.tight_layout()
    plt.savefig("path_joiner.png", dpi=150, facecolor="white")
    plt.savefig("path_joiner.svg", facecolor="white")


if __name__ == "__main__":
    main()
