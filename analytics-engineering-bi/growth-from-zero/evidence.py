"""Write evidence.txt and results.json. Every number in the README comes from here. Seeded; the portfolio is fictional
and every reader was run rather than modelled."""

from __future__ import annotations

import json
import platform
import sqlite3
import warnings
from typing import Any, Dict, List, Tuple

import duckdb
import explore as E
import numpy as np
import pandas as pd
import polars as pl

SEED = 7
THRESHOLD = 0.20


def case_name(o: float, n: float) -> str:
    return f"{o:>4d} -> {n:<4d}"


def section_readers() -> List[str]:
    out = [f"{'old -> new':14s} " + " ".join(f"{k:>17s}" for k in E.READERS)]
    for o, n in E.CASES:
        got = E.read_pair(o, n)
        out.append(f"{case_name(o, n):14s} " + " ".join(f"{E.show(got[k]):>17s}" for k in E.READERS)
                   + f"   {len({E.show(v) for v in got.values()})} distinct")
    return out


def section_conventions() -> List[str]:
    out = [f"{'old -> new':14s} " + " ".join(f"{k:>14s}" for k in E.CONVENTIONS)]
    for o, n in E.CASES:
        vals = [E.show(float(E.convention(c, [o], [n])[0])) for c in E.CONVENTIONS]
        out.append(f"{case_name(o, n):14s} " + " ".join(f"{v:>14s}" for v in vals) + f"   {len(set(vals))} distinct")
    return out


def section_portfolio(p: pd.DataFrame) -> Tuple[List[str], Dict[str, Any]]:
    counts = p["kind"].value_counts()
    gone = int(((p["kind"] == "positive") & (p["new"] == 0)).sum())
    out = [f"{len(p)} fictional product lines: {counts['positive']} with a profit last year ({gone} of them discontinued), "
           f"{counts['loss']} with a loss,",
           f"{counts['new']} new (base 0), {counts['dormant']} dormant (0 both years), {counts['small']} with a base "
           f"under $200. Total profit {p['old'].sum():,d} -> {p['new'].sum():,d} ({p['new'].sum() / p['old'].sum() - 1:+.2%}).",
           f"{'convention':16s} {'right way':>10s} {'wrong way':>10s} {'says 0%':>8s} {'blank':>6s}"]
    res = {}
    for c in E.CONVENTIONS:
        v = E.verdicts(E.convention(c, p["old"], p["new"]), p["old"], p["new"])
        res[c] = v
        out.append(f"{c:16s} {v['right']:10d} {v['wrong_way']:10d} {v['says_flat']:8d} {v['blank']:6d}")
    loss = p[p["kind"] == "loss"]
    cl = E.convention("classic", loss["old"], loss["new"])
    out.append(f"classic is wrong on {int((np.sign(cl) != np.sign(loss['new'] - loss['old'])).sum())} of {len(loss)} "
               f"loss-making lines: dividing by a negative base flips the sign every time.")
    return out, res


def section_headline(p: pd.DataFrame) -> Tuple[List[str], Dict[str, float]]:
    f = p.assign(old=p["old"].astype(float), new=p["new"].astype(float))
    g = (f["new"] - f["old"]) / f["old"]
    con = sqlite3.connect(":memory:")
    con.execute("CREATE TABLE r (o REAL, n REAL)")
    con.executemany("INSERT INTO r VALUES (?, ?)", list(zip(f["old"], f["new"])))
    con.execute("CREATE TABLE i (o INTEGER, n INTEGER)")
    con.executemany("INSERT INTO i VALUES (?, ?)", [(int(a), int(b)) for a, b in zip(p["old"], p["new"])])
    one = lambda sql: con.execute(sql).fetchone()[0]  # noqa: E731
    dk = duckdb.connect()
    dk.register("f", f)
    duck = lambda sql: dk.execute(sql).fetchone()[0]  # noqa: E731
    with warnings.catch_warnings(), np.errstate(invalid="ignore"):
        warnings.simplefilter("ignore")
        rows = [
            ("growth of the total, SUM(new) / SUM(old) - 1", f["new"].sum() / f["old"].sum() - 1),
            ("pandas ((new - old) / old).mean()", float(g.mean())),
            ("pandas, inf replaced by NaN first", float(g.replace([np.inf, -np.inf], np.nan).mean())),
            ("pandas .median()", float(g.median())),
            ("NumPy np.mean", float(np.mean(g.to_numpy()))),
            ("NumPy np.nanmean", float(np.nanmean(g.to_numpy()))),
            ("polars .mean()", pl.from_pandas(f).select(((pl.col("new") - pl.col("old")) / pl.col("old")).mean()).item()),
            ("DuckDB AVG((new - old) / old)", duck("SELECT AVG((new - old) / old) FROM f")),
            ("DuckDB AVG((new - old) / NULLIF(old, 0))", duck("SELECT AVG((new - old) / NULLIF(old, 0)) FROM f")),
            ("SQLite AVG, REAL columns", one("SELECT AVG((n - o) / o) FROM r")),
            ("SQLite AVG, INTEGER columns", one("SELECT AVG((n - o) / o) FROM i")),
            ("SQLite AVG(COALESCE((n - o) / o, 0)), REAL", one("SELECT AVG(COALESCE((n - o) / o, 0)) FROM r")),
        ]
    out = [f"{name:46s} {E.show(v):>12s}" for name, v in rows]
    figures = sorted({E.show(v) for _, v in rows[1:]})
    out.append(f"{len(figures)} different 'average growth' figures from {len(rows) - 1} readers of the same {len(p)} rows.")
    small = (p["kind"] == "small").to_numpy()
    fin = np.isfinite(g.to_numpy())
    out.append(f"The {int(small.sum())} lines with a base under $200 hold {p.loc[small, 'old'].sum() / p['old'].sum():.3%} of last "
               f"year's profit. Without them the +937.3% average is {g.to_numpy()[fin & ~small].mean():+.1%}.")
    return out, {name: (None if v is None or not np.isfinite(v) else float(v)) for name, v in rows}


def section_filter(p: pd.DataFrame) -> List[str]:
    f = p.assign(old=p["old"].astype(float), new=p["new"].astype(float))
    truth = set(p.loc[(p["new"] - p["old"]) > THRESHOLD * p["old"].abs(), "line"])
    fell = set(p.loc[p["new"] < p["old"], "line"])
    con = sqlite3.connect(":memory:")
    con.execute("CREATE TABLE r (line TEXT, o REAL, n REAL)")
    con.executemany("INSERT INTO r VALUES (?, ?, ?)", list(zip(f["line"], f["old"], f["new"])))
    con.execute("CREATE TABLE i (line TEXT, o INTEGER, n INTEGER)")
    con.executemany("INSERT INTO i VALUES (?, ?, ?)", [(a, int(b), int(c)) for a, b, c in zip(p["line"], p["old"], p["new"])])
    dk = duckdb.connect()
    dk.register("f", f)
    got: Dict[str, Any] = {
        "pandas ((new - old) / old) > 0.2": set(f.loc[(f["new"] - f["old"]) / f["old"] > THRESHOLD, "line"]),
        "polars filter": set(pl.from_pandas(f).filter((pl.col("new") - pl.col("old")) / pl.col("old") > THRESHOLD)["line"]),
        "DuckDB WHERE": {r[0] for r in dk.execute("SELECT line FROM f WHERE (new - old) / old > 0.2").fetchall()},
        "SQLite WHERE, REAL columns": {r[0] for r in con.execute("SELECT line FROM r WHERE (n - o) / o > 0.2")},
        "SQLite WHERE, INTEGER columns": {r[0] for r in con.execute("SELECT line FROM i WHERE (n - o) / o > 0.2")},
        "abs base, by hand": set(p.loc[E.convention("abs_base", p["old"], p["new"]) > THRESHOLD, "line"]),
    }
    try:
        got["Python list comprehension"] = {a for a, o, n in zip(p["line"], p["old"], p["new"]) if (n - o) / o > THRESHOLD}
    except ZeroDivisionError:
        first = int(np.flatnonzero(p["old"].to_numpy() == 0)[0])
        got["Python list comprehension"] = f"ZeroDivisionError at row {first}, no list at all"
    out = [f"{len(truth)} lines truly rose by more than 20% of the size of their base (new lines included).",
           f"{'reader':34s} {'passed':>7s} {'profit fell':>12s} {'risers missed':>14s}"]
    for name, s in got.items():
        out.append(f"{name:34s} {s}" if isinstance(s, str) else
                   f"{name:34s} {len(s):7d} {len(s & fell):12d} {len(truth - s):14d}")
    return out


def section_top10(p: pd.DataFrame) -> List[str]:
    gain = (p["new"] - p["old"]).to_numpy()
    by_gain = set(np.argsort(-gain, kind="stable")[:10])
    out = [f"{'ranked by':16s} {'tied at the top':>16s} {'new':>4s} {'small':>6s} {'loss':>5s} {'also top 10 by $':>17s} "
           f"{'median $ gain':>14s}"]
    for c in E.CONVENTIONS:
        v = E.convention(c, p["old"], p["new"])
        top = E.top10(v)
        kinds = p["kind"].to_numpy()[top]
        tied = int((v[~np.isnan(v)] == np.nanmax(v)).sum())
        out.append(f"{c:16s} {tied:16d} {int((kinds == 'new').sum()):4d} {int((kinds == 'small').sum()):6d} "
                   f"{int((kinds == 'loss').sum()):5d} {len(by_gain & set(top)):17d} {np.median(gain[top]):14,.0f}")
    out.append(f"{'dollar gain':16s} {1:16d} {'':4s} {'':6s} {'':5s} {10:17d} {np.median(gain[list(by_gain)]):14,.0f}")
    return out


def section_identify(p: pd.DataFrame) -> List[str]:
    steps = [("lines with a normal positive base", p["kind"] == "positive"),
             ("+ loss-making lines", p["kind"].isin(["positive", "loss"])),
             ("+ new lines (base 0)", p["kind"].isin(["positive", "loss", "new"])),
             ("every line", p["kind"].notna())]
    out = ["A report prints growth to 0.1%. Given its old, new and growth columns, which conventions fit?",
           f"{'report made with':16s} " + " ".join(f"{s[0]:>34s}" for s in steps)]
    for c in E.CONVENTIONS:
        fits = []
        for _, mask in steps:
            q = p[mask]
            fits.append(E.consistent(q["old"], q["new"], np.round(E.convention(c, q["old"], q["new"]), 3)))
        out.append(f"{c:16s} " + " ".join(f"{(str(len(f)) + ' fit' if len(f) > 1 else 'only ' + f[0]):>34s}" for f in fits))
    v = np.stack([np.round(E.convention(c, p["old"], p["new"]), 3) for c in E.CONVENTIONS if c != "midpoint"])
    same = np.all((v == v[0]) | (np.isnan(v) & np.isnan(v[0])), axis=0)
    out.append(f"On {int(same.sum())} of {len(p)} lines the five conventions other than midpoint print the same figure.")
    return out


def section_midpoint(p: pd.DataFrame) -> List[str]:
    m = E.convention("midpoint", p["old"], p["new"])
    new, pos = (p["kind"] == "new").to_numpy(), ((p["kind"] == "positive") & (p["new"] > 0)).to_numpy()
    cl = E.convention("classic", p["old"], p["new"])
    o, n = p["old"].to_numpy(dtype=float), p["new"].to_numpy(dtype=float)
    with np.errstate(divide="ignore", invalid="ignore"):
        plain = (n - o) / ((n + o) / 2)
    cross = (o < 0) & (n > 0)
    return [
        f"{int(new.sum())} new lines earn {p.loc[new, 'new'].min():,d} to {p.loc[new, 'new'].max():,d}; midpoint prints "
        f"{len(set(np.round(m[new], 3)))} distinct value for all of them ({E.show(float(m[new][0]))}).",
        f"{int(np.isclose(np.abs(m), 2).sum())} of {len(p)} lines sit at the +/-200% limit.",
        f"On the {int(pos.sum())} continuing positive lines, midpoint differs from classic by "
        f"{np.abs(m[pos] - cl[pos]).mean() * 100:.2f} pp on average and {np.abs(m[pos] - cl[pos]).max() * 100:.2f} pp at most.",
        f"Classic +100.0% is midpoint {E.show(float(E.convention('midpoint', [50], [100])[0]))}; classic -50.0% is midpoint "
        f"{E.show(float(E.convention('midpoint', [100], [50])[0]))}. Up then back down sums to zero.",
        f"Without the absolute values, (new - old) / ((new + old) / 2): {int(cross.sum())} lines went from loss to profit, "
        f"{int((plain[cross] < 0).sum())} of them print a fall, as large as {plain[cross].min():.0%}. With them, all {int(cross.sum())} print +200.0%.",
    ]


def build() -> Tuple[str, Dict[str, Any]]:
    p = E.portfolio(SEED)
    port, scores = section_portfolio(p)
    head, headline = section_headline(p)
    sections = [
        ("Eight changes, seven real readers", section_readers()),
        ("The same eight changes, six conventions", section_conventions()),
        ("A fictional portfolio: does the growth column point the way profit moved?", port),
        ("The headline 'average growth across product lines'", head),
        ("The filter 'grew by more than 20%'", section_filter(p)),
        ("The ten fastest-growing lines", section_top10(p)),
        ("Which convention did the report use?", section_identify(p)),
        ("What the midpoint formula costs", section_midpoint(p)),
    ]
    env = (f"python {platform.python_version()}, duckdb {duckdb.__version__}, sqlite {sqlite3.sqlite_version}, pandas "
           f"{pd.__version__}, polars {pl.__version__}, numpy {np.__version__}")
    text = "growth-from-zero evidence (seeded; fictional portfolio, real engines)\n" + env + "\n"
    for i, (title, lines) in enumerate(sections, 1):
        text += f"\n{i}. {title}\n" + "\n".join(lines) + "\n"
    return text, {"scores": scores, "headline": headline}


def main() -> None:
    text, res = build()
    open("evidence.txt", "w").write(text)
    json.dump(res, open("results.json", "w"), indent=1)
    print(text)


if __name__ == "__main__":
    main()
