"""glob_semantics.png / .svg: left, which CSVs each matcher misses for '**/*.csv' (every CSV in a 2,000-file repo);
right, files missed and extra for 'data/*.csv' (CSVs directly in data/)."""

from __future__ import annotations

import json

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

INK, MUTED, OK = "#1f2933", "#6b7684", "#7fb38f"
KIND_COLS = {"top level": "#2b6cb0", "nested": "#8fbcd9", "hidden file": "#e8a33d", "in hidden dir": "#f2c94c",
             "upper-case .CSV": "#9b59b6", "not a CSV": "#c0392b", "data top": "#4a90c2"}


def main() -> None:
    sc = json.load(open("results.json"))["study"]["scored"]["intents"]
    a, b = sc["every CSV"], sc["CSVs directly in data/"]
    ms = sorted(a["matchers"], key=lambda m: a["matchers"][m]["missed"])
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(15, 7.2), sharey=True)
    for i, m in enumerate(ms):
        v = a["matchers"][m]
        a1.barh(i, v["matched"], color=OK)
        left = v["matched"]
        for k, n in v["missed_by_kind"].items():
            a1.barh(i, n, left=left, color=KIND_COLS[k], label=k if i == len(ms) - 1 else None)
            left += n
        a1.text(v["matched"] - 12, i, f"{v['matched']}", va="center", ha="right", fontsize=8.5, color=INK)
    a1.set_yticks(range(len(ms)), ms, fontsize=9)
    a1.invert_yaxis()
    a1.set_xlabel(f"CSV files found (green) and missed, by kind, of {a['want']:,}", fontsize=9, color=MUTED)
    a1.set_title("'**/*.csv' meaning every CSV in the repo", loc="left", fontsize=10, color=INK)
    a1.legend(fontsize=8, frameon=False, loc="upper left", bbox_to_anchor=(0, -0.09), ncol=5, title="missed:",
              title_fontsize=8, alignment="left")

    for i, m in enumerate(ms):
        v = b["matchers"][m]
        a2.barh(i, -v["missed"], color=KIND_COLS["upper-case .CSV"])
        left = 0
        for k, n in v["extra_by_kind"].items():
            a2.barh(i, n, left=left, color=KIND_COLS[k])
            left += n
        a2.text(max(left, 0) + 4, i, f"-{v['missed']} / +{v['extra']}", va="center", fontsize=8.5, color=INK)
    a2.axvline(0, color=INK, lw=0.8)
    a2.set_xlim(-40, 300)
    a2.set_xlabel(f"left: wanted files missed   right: extra files matched (of {b['want']} wanted)",
                  fontsize=9, color=MUTED)
    a2.set_title("'data/*.csv' meaning CSVs directly in data/", loc="left", fontsize=10, color=INK)
    handles = [plt.Rectangle((0, 0), 1, 1, color=KIND_COLS[k]) for k in ("nested", "hidden file", "in hidden dir")]
    a2.legend(handles, ["extra: nested", "extra: hidden file", "extra: in hidden dir"], fontsize=8, frameon=False,
              loc="upper left", bbox_to_anchor=(0, -0.09), ncol=3)
    for ax in (a1, a2):
        for s in ("top", "right"):
            ax.spines[s].set_visible(False)
    fig.suptitle("The wildcard matched too much (and too little): one pattern, 16 matchers, 2,000 files",
                 x=0.01, ha="left", fontsize=14, color=INK, weight="bold")
    plt.tight_layout()
    plt.savefig("glob_semantics.png", dpi=150, facecolor="white")
    plt.savefig("glob_semantics.svg", facecolor="white")


if __name__ == "__main__":
    main()
