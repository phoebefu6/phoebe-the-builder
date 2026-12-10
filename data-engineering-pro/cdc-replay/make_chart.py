"""cdc_replay.png / .svg: with all three delivery hazards, left: mirror rows wrong by kind per applier; middle: ledger
money over- and under-counted per applier; right: the dedupe window against ids held and accounts still wrong."""

from __future__ import annotations

import json

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

INK, MUTED = "#1f2933", "#6b7684"
C = {"stale": "#e8a33d", "zombie": "#c0392b", "missing": "#8fbcd9", "over": "#c0392b", "under": "#2b6cb0"}


def main() -> None:
    r = json.load(open("results.json"))["study"]
    a = r["variants"]["all three"]["appliers"]
    mir = [k for k in a if k.startswith("mirror")]
    led = [k for k in a if k.startswith("ledger")]
    fig, (a1, a2, a3) = plt.subplots(1, 3, figsize=(16, 5.6), gridspec_kw={"width_ratios": [1, 1.15, 0.9]})

    for i, k in enumerate(mir):
        left = 0
        for part in ("stale", "zombie", "missing"):
            n = a[k][part]
            a1.barh(i, n, left=left, color=C[part], label=part if i == 0 else None)
            left += n
        a1.text(left + 5, i, str(left) if left else "0 - exact", va="center", fontsize=9, color=INK)
    a1.set_yticks(range(len(mir)), [k.replace("mirror: ", "") for k in mir], fontsize=9)
    a1.invert_yaxis()
    a1.set_xlim(0, 470)
    a1.set_title("MIRROR of current balances: rows wrong", loc="left", fontsize=10, color=INK)
    a1.legend(fontsize=8, frameon=False, loc="upper left", bbox_to_anchor=(0, -0.08), ncol=3)

    for i, k in enumerate(led):
        a2.barh(i, a[k]["over"] / 1000, color=C["over"], label="over-counted" if i == 0 else None)
        a2.barh(i, -a[k]["under"] / 1000, color=C["under"], label="under-counted" if i == 0 else None)
        txt = "0 - exact" if not (a[k]["over"] or a[k]["under"]) else f"{a[k]['accounts_wrong']} accounts wrong"
        a2.text(a[k]["over"] / 1000 + 20, i, txt, va="center", fontsize=9, color=INK)
    a2.axvline(0, color=INK, lw=0.8)
    a2.set_yticks(range(len(led)), [k.replace("ledger: ", "") for k in led], fontsize=9)
    a2.invert_yaxis()
    a2.set_xlim(-250, 1700)
    a2.set_xlabel("money, thousands (true total 8,142k)", fontsize=9, color=MUTED)
    a2.set_title("LEDGER summing the amounts: money wrong", loc="left", fontsize=10, color=INK)
    a2.legend(fontsize=8, frameon=False, loc="upper left", bbox_to_anchor=(0, -0.12), ncol=2)

    w = r["windows"]
    xs = [max(v["ids_held"], 1) for v in w.values()]
    ys = [v["accounts_wrong"] for v in w.values()]
    a3.plot(xs, ys, marker="o", color=INK)
    for (lab, v), x, y in zip(w.items(), xs, ys):
        off = (4, -14) if lab == "10,000" else (4, 6)
        a3.annotate(lab, (x, y), textcoords="offset points", xytext=off, fontsize=8, color=MUTED)
    a3.set_xscale("log")
    a3.set_xlabel("event ids the dedupe table holds (log scale)", fontsize=9, color=MUTED)
    a3.set_ylabel("ledger accounts still wrong", fontsize=9, color=MUTED)
    a3.set_title("Dedupe window: ids held vs still wrong", loc="left", fontsize=10, color=INK)
    a3.set_ylim(-30, 640)

    for ax in (a1, a2, a3):
        for s in ("top", "right"):
            ax.spines[s].set_visible(False)
    fig.suptitle("The replay double-counted: one CDC log with late retries, an ops replay and 8 consumer crashes",
                 x=0.01, ha="left", fontsize=14, color=INK, weight="bold")
    plt.tight_layout()
    plt.savefig("cdc_replay.png", dpi=150, facecolor="white")
    plt.savefig("cdc_replay.svg", facecolor="white")


if __name__ == "__main__":
    main()
