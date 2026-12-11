"""watermark_lateness.png / .svg: left, revenue lost against how long each window waits; middle, the dinner peak as
first published against the truth; right, the global-watermark delay sweep split by who loses."""

from __future__ import annotations

import json

import explore as E
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

INK, MUTED, GRID = "#1f2933", "#6b7684", "#e5e7eb"
C = {"truth": "#1f2933", "global watermark, 2 min": "#c0392b", "per-partition min, 2 min": "#2b6cb0",
     "per-partition min, 2 min, idle 1 min": "#e8a33d", "under": "#c0392b", "rest": "#8fbcd9"}


def main() -> None:
    r = json.load(open("results.json"))["study"]
    a = r["variants"]["all three"]["strategies"]
    fig, (a1, a2, a3) = plt.subplots(1, 3, figsize=(17, 5.8), gridspec_kw={"width_ratios": [1.1, 1.2, 1]})

    offs = {"processing-time windows": (6, 14), "global watermark, 10 s": (6, 4), "global watermark, 2 min": (6, -12),
            "global watermark, 30 min": (-6, 50), "per-partition min, 2 min": (-10, 8),
            "per-partition min, 2 min, idle 1 min": (6, 6), "per-partition min + idle + 2 h updates": (6, -16),
            "nightly batch at 01:00": (-8, 30)}
    for name, x in a.items():
        lat = max(x["lat_p99"], 1)
        col = "#2f855a" if x["final_wrong"] == 0 else INK
        a1.scatter(lat, x["dropped_pct"], s=46, color=col, zorder=3)
        lab = name + (f"  ({x['final_wrong']} windows wrong)" if name == "processing-time windows" else "")
        ha = "right" if offs[name][0] < 0 else "left"
        a1.annotate(lab, (lat, x["dropped_pct"]), textcoords="offset points", xytext=offs[name], fontsize=8,
                    color=MUTED, ha=ha, arrowprops={"arrowstyle": "-", "color": "#b8c0cc", "lw": 0.6})
    a1.set_xscale("log")
    a1.set_xlabel("p99 wait after a window ends, seconds (log)", fontsize=9, color=MUTED)
    a1.set_ylabel("revenue silently dropped, %", fontsize=9, color=MUTED)
    a1.set_title("Every strategy: revenue lost vs waiting (green = final numbers exact)", loc="left", fontsize=10,
                 color=INK)
    a1.set_ylim(-0.5, 4.2)
    a1.set_xlim(0.7, 3e5)

    names = ("global watermark, 2 min", "per-partition min, 2 min", "per-partition min, 2 min, idle 1 min")
    s = E.series(227, names)
    hrs = [17 + i / 12 for i in range(len(s["truth"]))]
    a2.axvspan(18, 18 + 25 / 60, color="#fdecc8", zorder=0)
    a2.text(18.02, max(s["truth"]) / 100 * 0.97, "region 1\nproducer\nstalled", fontsize=8, color=MUTED)
    a2.plot(hrs, [v / 100 for v in s["truth"]], color=C["truth"], lw=2.2, label="truth")
    for nm, ls in zip(names, ("-", "--", ":")):
        a2.plot(hrs, [v / 100 for v in s[nm]], color=C[nm], lw=1.4, ls=ls, label=nm)
    a2.set_xlabel("event time, hour of day", fontsize=9, color=MUTED)
    a2.set_ylabel("revenue per 5-min window, as first published", fontsize=9, color=MUTED)
    a2.set_title("Dinner peak: the stalled region's 25 minutes vanish", loc="left", fontsize=10, color=INK)
    a2.legend(fontsize=8, frameon=False, loc="upper left", bbox_to_anchor=(0, -0.12), ncol=2)

    sw = r["sweep"]
    xs = [max(int(k), 1) for k in sw]
    a3.plot(xs, [v["under_dropped_pct"] for v in sw.values()], marker="o", color=C["under"],
            label="underground couriers' revenue")
    a3.plot(xs, [v["rest_dropped_pct"] for v in sw.values()], marker="o", color=C["rest"],
            label="everyone else's revenue")
    a3.set_xscale("log")
    a3.set_xticks([1, 10, 60, 600, 3600], ["0", "10 s", "1 min", "10 min", "1 h"])
    a3.set_xlabel("global watermark delay", fontsize=9, color=MUTED)
    a3.set_ylabel("share dropped, %", fontsize=9, color=MUTED)
    a3.set_title("Who loses: late data is not random", loc="left", fontsize=10, color=INK)
    a3.legend(fontsize=8, frameon=False, loc="upper right")

    for ax in (a1, a2, a3):
        ax.grid(color=GRID, lw=0.6)
        ax.set_axisbelow(True)
        for sp in ("top", "right"):
            ax.spines[sp].set_visible(False)
    fig.suptitle("The late events never landed: one day of courier events through eight watermark strategies",
                 x=0.01, ha="left", fontsize=14, color=INK, weight="bold")
    plt.tight_layout()
    plt.savefig("watermark_lateness.png", dpi=150, facecolor="white")
    plt.savefig("watermark_lateness.svg", facecolor="white")


if __name__ == "__main__":
    main()
