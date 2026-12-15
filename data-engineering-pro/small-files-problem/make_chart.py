"""small_files.png / .svg: left, read calls and modelled remote seconds per full query against file count (same
1,000,000 rows every time); right, MB read for one hour of events by layout - too many files and too few row groups
both read more than they need."""

from __future__ import annotations

import json

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

INK, MUTED, VIOLET, PERI, SKY = "#1f2933", "#6b7684", "#5b4bb7", "#9aa5f0", "#7cc4e8"
FULL, HOUR = "SUM(amount) (one column)", "one hour by event_ts"


def main() -> None:
    r = json.load(open("results.json"))
    lay = r["layouts"]
    multi = [k for k in lay if not k.startswith("1 file")]
    files = [lay[k]["files"] for k in multi]
    calls = [lay[k]["q"][FULL]["duckdb"]["calls"] for k in multi]
    secs = [lay[k]["q"][FULL]["duckdb"]["remote"]["secs"] for k in multi]
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(13, 5.2), gridspec_kw={"width_ratios": [1.15, 1]})
    a1.plot(files, calls, "o-", color=VIOLET, lw=2, label="read calls (measured)")
    for x, y, s in zip(files, calls, secs):
        a1.annotate(f"{y:,} calls\n~{s:.1f} s remote", (x, y), textcoords="offset points", xytext=(12, -24) if x == files[0] else (-8, 10),
                    ha="left" if x == files[0] else "right", fontsize=8.5, color=INK)
    a1.set_xscale("log", base=2)
    a1.set_yscale("log")
    a1.set_ylim(3, 30_000)
    a1.set_xlim(4, 6000)
    a1.set_xticks(files, [f"{f:,}" for f in files])
    a1.set_xlabel("files holding the same 1,000,000 rows", color=INK)
    a1.set_ylabel("read calls per full query (DuckDB)", color=INK)
    a1.set_title("Two reads per file, whatever the file holds", loc="left", fontsize=11, color=INK)
    for s in ("top", "right"):
        a1.spines[s].set_visible(False)
    order = ["1 file, 1 row group", "1 file, 8 row groups", "8 files", "64 files", "512 files", "4,096 files"]
    mb = [lay[k]["q"][HOUR]["duckdb"]["bytes"] / 1e6 for k in order]
    cols = [PERI if k == "1 file, 1 row group" else SKY if k == "4,096 files" else VIOLET for k in order]
    a2.barh(range(len(order)), mb, color=cols)
    for i, v in enumerate(mb):
        a2.text(v + 0.4, i, f"{v:.1f} MB", va="center", fontsize=8.5, color=INK)
    a2.set_yticks(range(len(order)), order, fontsize=9)
    a2.invert_yaxis()
    a2.set_xlabel(f"MB read for one hour of events ({r['want'][HOUR]:,} rows)", color=INK)
    a2.set_title("Over-compaction reads more too", loc="left", fontsize=11, color=INK)
    for s in ("top", "right"):
        a2.spines[s].set_visible(False)
    fig.text(0.01, 0.01, "Seed 230, fictional events. Calls and MB counted through a filesystem wrapper; remote seconds "
             "are a model (30 ms first byte, 16 requests in flight, 200 MB/s).", fontsize=8, color=MUTED)
    plt.tight_layout(rect=(0, 0.04, 1, 1))
    plt.savefig("small_files.png", dpi=150)
    plt.savefig("small_files.svg")


if __name__ == "__main__":
    main()
