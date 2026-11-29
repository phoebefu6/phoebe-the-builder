"""merge_key.png / merge_key.svg: left, each reader's verdict on the nine fixtures; right, what each reader makes
of the 300-service fleet (services exactly as the author meant)."""

from __future__ import annotations

import json

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.colors import ListedColormap  # noqa: E402

INK, MUTED = "#1f2933", "#6b7684"
CODE = {"spec": 0, "other": 1, "refuse": 2, "literal": 3}
COLS = ["#7fb38f", "#e8a33d", "#f2c94c", "#c0392b"]
LETTER = {"spec": "S", "other": "O", "refuse": "R", "literal": "L"}


def main() -> None:
    res = json.load(open("results.json"))["study"]
    m, fl = res["matrix"], res["fleet"]
    fx, rd = list(m), list(next(iter(m.values())))
    meta = fl["_meta"]
    grid = [[CODE[m[f][r]["verdict"]] for f in fx] for r in rd]
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(15, 6.6), gridspec_kw={"width_ratios": [1.35, 1]})
    a1.imshow(grid, cmap=ListedColormap(COLS), vmin=0, vmax=3, aspect="auto")
    for i, r in enumerate(rd):
        for j, f in enumerate(fx):
            v = m[f][r]["verdict"]
            a1.text(j, i, LETTER[v], ha="center", va="center", fontsize=9,
                    color="white" if v == "literal" else INK)
    a1.set_xticks(range(len(fx)), [f.replace(" ", "\n", 1) for f in fx], fontsize=8)
    a1.xaxis.tick_top()
    a1.set_yticks(range(len(rd)), rd, fontsize=9)
    a1.tick_params(length=0)
    for s in a1.spines.values():
        s.set_visible(False)
    a1.set_title("S = YAML 1.1 merge spec   L = kept << as a key, merged nothing   R = refused   O = other",
                 loc="left", fontsize=9.5, color=INK, pad=40)
    n = meta["services"]
    vals, cols, labs = [], [], []
    for r in rd:
        v = fl[r]
        if v["refused"]:
            vals.append(n * 0.1)
            cols.append("#f2c94c")
            labs.append(f"refused the file ({v['refused']})")
        else:
            vals.append(max(v["exact"], 3))
            cols.append("#c0392b" if v["exact"] == 0 else "#5b8db8")
            labs.append(f"{v['exact']} exact, {v['missing']:,} settings missing")
    a2.barh(range(len(rd)), vals, color=cols, height=0.7)
    for i, lab in enumerate(labs):
        a2.text(vals[i] + 4, i, lab, va="center", fontsize=8, color=INK)
    a2.axvline(n, color=MUTED, lw=0.8, ls=":")
    a2.set_ylim(len(rd) - 0.5, -0.5)
    a2.set_yticks([])
    a2.set_xlim(0, n * 1.75)
    a2.set_xlabel(f"services exactly as the author meant, of {n}", fontsize=8.5, color=MUTED)
    for s in ("top", "right", "left"):
        a2.spines[s].set_visible(False)
    a2.set_title(f"Fleet of {n}: no reader gets the {meta['nested']} nested overrides right", loc="left",
                 fontsize=10, color=INK, pad=40)
    fig.text(0.01, 0.015, "blue = merges, but shallow: overriding db.host drops db.port, pool and ssl.   red = "
             "merged nothing, no error.   yellow = refused.  All data fictional, seeded Generator(217).",
             fontsize=8, color=MUTED)
    fig.suptitle("The override did not apply: `<<: *defaults` through 13 YAML readers", x=0.01, ha="left",
                 fontsize=12, color=INK)
    plt.tight_layout(rect=(0, 0.035, 1, 0.97))
    plt.savefig("merge_key.png", dpi=150)
    plt.savefig("merge_key.svg")
    print("wrote merge_key.png / merge_key.svg")


if __name__ == "__main__":
    main()
