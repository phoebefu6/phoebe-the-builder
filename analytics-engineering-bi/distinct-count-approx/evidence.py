"""Write evidence.txt and results.json. Every number in the README comes from here. Seeded; all ids are fictional
random numbers and every reader was run rather than modelled."""

from __future__ import annotations

import json
import platform
from typing import Any, Dict, List, Tuple

import duckdb
import explore as E
import numpy as np
import polars as pl

SEED = 7
SIZES = [100, 1_000, 10_000, 100_000]
TRIALS = 100
GROWTHS = [0.01, 0.02, 0.05, 0.10, 0.20]
WEEK_BASE, WEEK_TRIALS = 5_000, 300
CUT = 1_000


def pct(v: float, signed: bool = True) -> str:
    return f"{v * 100:+.2f}%" if signed else f"{v * 100:.2f}%"


def section_accuracy(rng: np.random.Generator) -> Tuple[List[str], Dict[str, Any]]:
    out = [f"{TRIALS} tables per size, each with fresh random ids. Error = estimate / exact - 1.",
           f"{'true count':>10s} {'reader':36s} {'bias':>8s} {'sd':>8s} {'worst':>8s} {'within 2%':>10s} {'within 10%':>11s}"]
    res: Dict[str, Any] = {"errors": {}, "sd": {}}
    for n in SIZES:
        groups = [E.fresh_ids(rng, n) for _ in range(TRIALS)]
        c = E.count_groups(E.table(groups))
        exact = c["exact"].to_numpy()
        errs = {E.READERS[k]: E.rel_err(c[k].to_numpy(), exact) for k in E.READERS}
        for p in E.HAND_P:
            errs[f"hand-written HLL, {2 ** p:,d} registers"] = E.rel_err(np.array([E.hll(g, p) for g in groups]), exact)
        for name, e in errs.items():
            s = E.summary(e)
            out.append(f"{n:10,d} {name:36s} {pct(s['bias']):>8s} {pct(s['sd'], False):>8s} {pct(s['worst'], False):>8s} "
                       f"{s['within_2']:10.0%} {s['within_10']:11.0%}")
            res["sd"].setdefault(name, []).append(s["sd"])
            if n == SIZES[-1]:
                res["errors"][name] = [float(x) for x in e]
    out.append("Textbook standard error 1.04 / sqrt(registers): " + ", ".join(
        f"{2 ** p:,d} registers {pct(E.theory(p), False)}" for p in E.HAND_P) + ".")
    duck, pol = (float(np.mean(res["sd"][E.READERS[k]])) for k in ("duckdb", "polars"))
    out.append(f"Mean sd over the four sizes: DuckDB {pct(duck, False)}, polars {pct(pol, False)}. DuckDB behaves like "
               f"a 64-register sketch and polars like a 16,384-register one; the gap is {duck / pol:.1f}x.")
    return out, res


def section_small(rng: np.random.Generator) -> List[str]:
    out = [f"{'true count':>10s} {'duckdb exactly right':>21s} {'duckdb range':>14s} {'polars exactly right':>21s} {'polars range':>14s}"]
    for n in [1, 2, 5, 10, 20, 50, 100, 500]:
        c = E.count_groups(E.table([E.fresh_ids(rng, n) for _ in range(200)]))
        row = f"{n:10d}"
        for k in ("duckdb", "polars"):
            v = c[k].to_numpy()
            row += f" {float((v == c['exact'].to_numpy()).mean()):21.1%} {f'{v.min()} to {v.max()}':>14s}"
        out.append(row)
    return out


def section_same_ids() -> List[str]:
    """The same 100,000 customers, stored and delivered in different ways."""
    ids = np.arange(1, 100_001, dtype=np.int64)
    shuffled = np.random.default_rng(SEED).permutation(ids)
    con = duckdb.connect()
    forms = {
        "BIGINT, in order": pl.DataFrame({"id": ids}),
        "BIGINT, shuffled": pl.DataFrame({"id": shuffled}),
        "BIGINT, every row 30 times": pl.DataFrame({"id": np.tile(ids, 30)}),
        "INTEGER": pl.DataFrame({"id": ids.astype(np.int32)}),
        "DOUBLE": pl.DataFrame({"id": ids.astype(np.float64)}),
        "text ('1', '2', ...)": pl.DataFrame({"id": [str(i) for i in ids]}),
        "text with a prefix ('C1', ...)": pl.DataFrame({"id": [f"C{i}" for i in ids]}),
    }
    out = [f"{'the same 100,000 ids as':32s} {'exact':>8s} {'duckdb':>8s} {'polars':>8s}"]
    seen: Dict[str, set] = {"duckdb": set(), "polars": set()}
    for name, df in forms.items():
        con.register("t", df.to_arrow())
        exact, duck = con.execute("SELECT COUNT(DISTINCT id), approx_count_distinct(id) FROM t").fetchone()
        pol = int(df.select(pl.col("id").approx_n_unique()).item())
        seen["duckdb"].add(duck)
        seen["polars"].add(pol)
        out.append(f"{name:32s} {exact:8,d} {duck:8,d} {pol:8,d}")
    big = pl.DataFrame({"id": np.tile(ids, 30)}).to_arrow()
    runs = set()
    for threads in (1, 2, 8):
        con.execute(f"SET threads = {threads}")
        con.register("t", big)
        runs |= {con.execute("SELECT approx_count_distinct(id) FROM t").fetchone()[0] for _ in range(3)}
    con.close()
    out.append(f"DuckDB on 1, 2 and 8 threads, three runs each, 3,000,000 rows: {len(runs)} distinct answer "
               f"({', '.join(f'{r:,d}' for r in sorted(runs))}).")
    out.append(f"One set of customers, {len(seen['duckdb'])} DuckDB answers ({min(seen['duckdb']):,d} to "
               f"{max(seen['duckdb']):,d}) and {len(seen['polars'])} polars answers ({min(seen['polars']):,d} to "
               f"{max(seen['polars']):,d}). Order, duplicates and threads change nothing; the column type does.")
    return out


def section_direction(rng: np.random.Generator) -> Tuple[List[str], Dict[str, Any]]:
    out = [f"{WEEK_TRIALS} fictional sites per row, {WEEK_BASE:,d} visitors last week. 'Wrong way' = the report shows a "
           "fall when visitors rose.",
           f"{'true growth':>11s} {'returning':>10s} {'duckdb wrong way':>17s} {'polars wrong way':>17s} "
           f"{'duckdb prints':>20s} {'polars prints':>20s}"]
    res: Dict[str, Any] = {}
    for retained in (0.0, 0.8):
        for g in GROWTHS:
            groups: List[np.ndarray] = []
            for _ in range(WEEK_TRIALS):
                groups += E.two_weeks(rng, WEEK_BASE, g, retained)
            c = E.count_groups(E.table(groups))
            row = f"{g:11.0%} {retained:10.0%}"
            spans = ""
            for k in ("duckdb", "polars"):
                v = c[k].to_numpy().astype(float)
                change = v[1::2] / v[0::2] - 1
                wrong = float((change < 0).mean())
                res[f"{k}|{retained}|{g}"] = wrong
                row += f" {wrong:17.1%}"
                spans += f" {f'{change.min():+.1%} to {change.max():+.1%}':>20s}"
            out.append(row + spans)
    return out, res


def section_ranking(rng: np.random.Generator) -> List[str]:
    trials, k, step, base = 200, 20, 0.05, 1_000
    sizes = [int(round(base * (1 + step) ** i)) for i in range(k)]
    groups = [E.fresh_ids(rng, s) for _ in range(trials) for s in sizes]
    c = E.count_groups(E.table(groups))
    out = [f"{trials} fictional months, {k} campaigns with true reach {sizes[0]:,d} to {sizes[-1]:,d}, each {step:.0%} "
           "above the one before.",
           f"{'reader':8s} {'names the true top campaign':>28s} {'true top 5 found, mean':>23s} {'worst rank given to the true top':>33s}"]
    for name in ("duckdb", "polars"):
        v = c[name].to_numpy().reshape(trials, k)
        order = np.argsort(-v, axis=1, kind="stable")
        top1 = float((order[:, 0] == k - 1).mean())
        top5 = float(np.mean([len(set(o[:5]) & set(range(k - 5, k))) for o in order]))
        worst = int(max(int(np.where(o == k - 1)[0][0]) + 1 for o in order))
        out.append(f"{name:8s} {top1:28.1%} {top5:23.2f} {worst:33d}")
    return out


def section_threshold(rng: np.random.Generator) -> List[str]:
    sizes = rng.integers(800, 1201, size=2_000)
    c = E.count_groups(E.table([E.fresh_ids(rng, int(s)) for s in sizes]))
    exact = c["exact"].to_numpy()
    truth = exact >= CUT
    out = [f"2,000 fictional audience segments with 800 to 1,200 members; the rule publishes a segment with at least "
           f"{CUT:,d}. {int(truth.sum()):,d} truly qualify.",
           f"{'reader':8s} {'published':>10s} {'published but too small':>24s} {'smallest published':>19s} "
           f"{'withheld but big enough':>24s} {'wrong calls':>12s}"]
    for name in ("duckdb", "polars"):
        said = c[name].to_numpy() >= CUT
        fp, fn = said & ~truth, ~said & truth
        out.append(f"{name:8s} {int(said.sum()):10,d} {int(fp.sum()):24d} {int(exact[said].min()):19d} "
                   f"{int(fn.sum()):24d} {float((said != truth).mean()):12.1%}")
    return out


def section_ratio(rng: np.random.Generator) -> List[str]:
    stores, visitors, buyers = 500, 4_000, 200
    groups: List[np.ndarray] = []
    for _ in range(stores):
        v = E.fresh_ids(rng, visitors)
        groups += [v, v[:buyers]]
    c = E.count_groups(E.table(groups))
    out = [f"{stores} fictional stores, each with {visitors:,d} visitors of whom {buyers} bought: the true conversion "
           f"rate is {buyers / visitors:.2%} everywhere.",
           f"{'reader':8s} {'lowest':>8s} {'highest':>8s} {'sd':>8s} {'stores printed 4.5% to 5.5%':>28s}"]
    for name in ("duckdb", "polars"):
        v = c[name].to_numpy().astype(float)
        rate = v[1::2] / v[0::2]
        out.append(f"{name:8s} {rate.min():8.2%} {rate.max():8.2%} {rate.std(ddof=1) * 100:7.2f}pp "
                   f"{float(((rate >= 0.045) & (rate <= 0.055)).mean()):28.1%}")
    out.append("A ratio of two approximate counts carries both errors: the stores are identical and the league table "
               "is not.")
    return out


def build() -> Tuple[str, Dict[str, Any]]:
    rng = np.random.default_rng(SEED)
    acc, res = section_accuracy(rng)
    direction, flips = section_direction(rng)
    sections = [
        ("How far off is one answer?", acc),
        ("Small counts", section_small(rng)),
        ("The same customers, stored differently", section_same_ids()),
        ("Did unique visitors grow this week?", direction),
        ("Which campaign reached the most people?", section_ranking(rng)),
        (f"The rule 'publish a segment with at least {CUT:,d} members'", section_threshold(rng)),
        ("Conversion rate from two approximate counts", section_ratio(rng)),
    ]
    env = (f"python {platform.python_version()}, duckdb {duckdb.__version__}, polars {pl.__version__}, "
           f"numpy {np.__version__}")
    text = "distinct-count-approx evidence (seeded; fictional ids, real engines)\n" + env + "\n"
    for i, (title, lines) in enumerate(sections, 1):
        text += f"\n{i}. {title}\n" + "\n".join(lines) + "\n"
    return text, {"errors": res["errors"], "flips": flips}


def main() -> None:
    text, res = build()
    open("evidence.txt", "w").write(text)
    json.dump(res, open("results.json", "w"), indent=1)
    print(text)


if __name__ == "__main__":
    main()
