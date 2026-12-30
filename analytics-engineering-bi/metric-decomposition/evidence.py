"""Run every study and write evidence.txt + results.json. Seeded; the same numbers every run."""

from __future__ import annotations

import json
import platform
from typing import Any, Dict, List, Tuple

import explore as E
import numpy as np

SIZES = [0.02, 0.05, 0.10, 0.20, 0.40]
EX_BEFORE, EX_AFTER = (100_000.0, 0.03, 60.0), (115_000.0, 0.0285, 69.6)
LABEL = {"one_at_a_time": "one at a time, others at before", "after_base": "one at a time, others at after",
         "rescaled": "one at a time, stretched to add up", "shapley": "average of all orders (Shapley)",
         "lmdi": "log-mean (LMDI)"}


def _total(b: np.ndarray, a: np.ndarray) -> np.ndarray:
    return a.prod(axis=1) - b.prod(axis=1)


def study_example() -> Tuple[List[str], Dict[str, Any]]:
    t = E.bridge_table(EX_BEFORE, EX_AFTER)
    out = [f"  revenue = visits x conversion x order value: 180,000 before, {180000 + t['total']:,.0f} after, "
           f"change {t['total']:+,.0f}",
           "  visits +15.0%, conversion -5.0%, order value +16.0%",
           "  method                                   visits   conversion   order value   bars add to   left over"]
    for m in E.METHODS:
        r = t["rows"][m]
        out.append(f"  {LABEL[m]:<36} {r[0]:>+10,.0f}   {r[1]:>+10,.0f}   {r[2]:>+11,.0f}   {r.sum():>+11,.0f}   "
                   f"{t['total'] - r.sum():>+9,.0f}")
    lo, hi = t["rows"]["waterfall_low"], t["rows"]["waterfall_high"]
    out.append(f"  waterfall, lowest of 6 orders        {lo[0]:>+10,.0f}   {lo[1]:>+10,.0f}   {lo[2]:>+11,.0f}")
    out.append(f"  waterfall, highest of 6 orders       {hi[0]:>+10,.0f}   {hi[1]:>+10,.0f}   {hi[2]:>+11,.0f}")
    w = t["orders"]
    n_v = int((np.abs(w).argmax(axis=1) == 0).sum())
    out.append(f"  largest bar: visits in {n_v} of 6 orders, order value in {6 - n_v} of 6 orders")
    out.append(f"  order value's bar runs from {lo[2] / t['total']:.1%} to {hi[2] / t['total']:.1%} of the change")
    payload = {"names": t["names"], "total": t["total"], "low": lo.tolist(), "high": hi.tolist(),
               "rows": {m: t["rows"][m].tolist() for m in E.METHODS}}
    return out, payload


def study_residual() -> Tuple[List[str], List[float]]:
    out = ["  typical change per driver   median left over   left over 10%+ of the change   left over larger than the change"]
    med = []
    for sd in SIZES:
        b, a = E.make_pairs(sd=sd)
        res = np.abs(1 - E.one_at_a_time(b, a).sum(axis=1) / _total(b, a))
        med.append(float(np.median(res)))
        out.append(f"  {sd:>6.0%}                      {np.median(res):>8.2%}           {(res >= 0.10).mean():>8.1%}"
                   f"                       {(res > 1).mean():>8.1%}")
    b, a = E.make_pairs(sd=0.10)
    r1, r2 = _total(b, a) - E.one_at_a_time(b, a).sum(axis=1), _total(b, a) - E.after_base(b, a).sum(axis=1)
    out.append(f"  at 10%: holding the others at the after value instead leaves the opposite sign in "
               f"{(np.sign(r1) != np.sign(r2)).mean():.1%} of pairs")
    return out, med


def study_order() -> Tuple[List[str], List[float]]:
    out = ["  typical change per driver   orders name different largest bars   median swing of the widest bar   "
           "a bar changes sign"]
    split = []
    for sd in SIZES:
        r = E.order_report(*E.make_pairs(sd=sd))
        split.append(float(r["split_top"].mean()))
        out.append(f"  {sd:>6.0%}                          {r['split_top'].mean():>8.1%}                     "
                   f"{np.median(r['swing']):>8.1%}                    {r['sign_flip'].mean():>6.1%}")
    b, a = E.make_pairs(sd=0.10)
    r = E.order_report(b, a)
    out.append(f"  at 10%: the widest bar swings by 25% or more of the change in {(r['swing'] >= 0.25).mean():.1%} of pairs, "
               f"and by more than the whole change in {(r['swing'] > 1).mean():.1%}")
    return out, split


def study_exact() -> List[str]:
    out = ["  typical change per driver   Shapley and LMDI name different largest bars   median gap, share of the change   "
           "gap in the widest 5% of pairs"]
    for sd in SIZES:
        b, a = E.make_pairs(sd=sd)
        s, lm = E.shapley(b, a), E.lmdi(b, a)
        gap = np.abs(s - lm).max(axis=1) / np.abs(_total(b, a))
        out.append(f"  {sd:>6.0%}                               {(E.top(s) != E.top(lm)).mean():>8.2%}"
                   f"                           {np.median(gap):>8.3%}                 {np.quantile(gap, 0.95):>8.2%}")
    out.append("  stretched one-at-a-time bars against Shapley:")
    for sd in SIZES:
        b, a = E.make_pairs(sd=sd)
        s, rs = E.shapley(b, a), E.rescaled(b, a)
        out.append(f"    {sd:>4.0%}: different largest bar {(E.top(rs) != E.top(s)).mean():>5.1%}, a bar with the opposite sign "
                   f"{(np.sign(rs) != np.sign(s)).any(axis=1).mean():>5.1%}, a bar over twice the Shapley bar "
                   f"{(np.abs(rs) > 2 * np.abs(s)).any(axis=1).mean():>5.1%}")
    return out


def study_chain() -> List[str]:
    p = E.make_path()
    out = [f"  {p.shape[0]:,d} fictional shops, 12 months, each driver moving about 5% a month",
           "  method                          median gap, year bridge vs sum of 12 monthly bridges   different largest bar"]
    for name, f in (("waterfall, visits first", lambda b, a: E.waterfall(b, a, (0, 1, 2))),
                    ("average of all orders (Shapley)", E.shapley), ("log-mean (LMDI)", E.lmdi)):
        one, ch = f(p[:, 0], p[:, -1]), E.chained(f, p)
        gap = np.abs(one - ch).max(axis=1) / np.abs(_total(p[:, 0], p[:, -1]))
        out.append(f"  {name:<32} {np.median(gap):>8.1%}                                          "
                   f"{(E.top(one) != E.top(ch)).mean():>8.1%}")
    out.append("  both versions add up to the same yearly change in every shop; only the split between drivers differs")
    return out


def study_zero() -> List[str]:
    b, a = E.make_lines()
    new, neg = b[:, 0] == 0, (b[:, 2] <= 0) | (a[:, 2] <= 0)
    lm = np.isnan(E.lmdi(b, a)).any(axis=1)
    out = [f"  {len(b)} fictional product lines, profit = units x price x margin rate",
           f"  new lines (zero units before): {int(new.sum())} of {len(b)}; zero or negative margin rate in either period: "
           f"{int(neg.sum())} of {len(b)}",
           f"  log-mean (LMDI) returns no answer on {int(lm.sum())} of {len(b)} lines, holding "
           f"{np.abs(_total(b, a))[lm].sum() / np.abs(_total(b, a)).sum():.1%} of the absolute profit change",
           f"  average of all orders (Shapley) returns an answer on {int(np.isfinite(E.shapley(b, a)).all(axis=1).sum())} "
           f"of {len(b)} lines"]
    tot = _total(b[new], a[new])
    first = E.waterfall(b[new], a[new], (0, 1, 2))[:, 0] / tot
    last = E.waterfall(b[new], a[new], (1, 2, 0))[:, 0] / tot
    out.append(f"  on the {int(new.sum())} new lines, a waterfall with units as the last bar gives units "
               f"{last.min():.1%} to {last.max():.1%} of the change and price and margin nothing")
    out.append(f"  with units as the first bar, units gets {first.min():.1%} to {first.max():.1%} of the change "
               f"(median {np.median(first):.1%}), and is more than 10 points from 100% on "
               f"{int((np.abs(first - 1) > 0.10).sum())} of {int(new.sum())} lines")
    return out


def study_split() -> List[str]:
    base = (100_000.0, 0.30, 0.10, 60.0)  # visits, add-to-basket rate, checkout rate, order value
    out = ["  conversion is reported as one driver, or as add-to-basket rate x checkout rate; revenue is identical",
           "  typical change per driver   visits bar moves (median, share of the change): Shapley    LMDI    "
           "Shapley names a different largest bar"]
    for sd in SIZES:
        b4, a4 = E.make_pairs(sd=sd, seed=41, base=base)
        b3, a3 = E.merge(b4, 1, 2), E.merge(a4, 1, 2)
        tot = np.abs(_total(b3, a3))
        s3, s4 = E.shapley(b3, a3), E.merge_sum(E.shapley(b4, a4))
        l3, l4 = E.lmdi(b3, a3), E.merge_sum(E.lmdi(b4, a4))
        out.append(f"  {sd:>6.0%}                                                            "
                   f"{np.median(np.abs(s3[:, 0] - s4[:, 0]) / tot):>8.3%}   {np.median(np.abs(l3[:, 0] - l4[:, 0]) / tot):>6.3%}"
                   f"          {(E.top(s3) != E.top(s4)).mean():>8.2%}")
    return out


def build() -> Tuple[str, Dict[str, Any]]:
    s1, example = study_example()
    s2, med = study_residual()
    s3, split = study_order()
    head = ["Metric decomposition: which driver moved it",
            f"Python {platform.python_version()}, NumPy {np.__version__}",
            "Fictional data, seeded. 5,000 before/after pairs of revenue = visits x conversion x order value per size of "
            "change; each driver changes independently.",
            "A joint change has no true split between its drivers. The bridges are compared with each other, not with a "
            "right answer."]
    sections = [("One change, every bridge", s1), ("The one-at-a-time bridge does not add up", s2),
                ("The waterfall depends on the order of the bars", s3),
                ("Two bridges that add up without an order", study_exact()),
                ("The yearly bridge is not the sum of the monthly bridges", study_chain()),
                ("New lines and negative margins", study_zero()),
                ("Splitting one driver into two", study_split())]
    txt = "\n".join(head) + "".join(f"\n\n{i}. {title}\n" + "\n".join(body) for i, (title, body) in enumerate(sections, 1)) + "\n"
    return txt, {"example": example, "sizes": SIZES, "residual_median": med, "order_split": split}


if __name__ == "__main__":
    text, res = build()
    open("evidence.txt", "w").write(text)
    json.dump(res, open("results.json", "w"), indent=1)
    print(text)
