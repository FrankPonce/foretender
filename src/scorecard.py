"""Points scorecard: combine rule signals into one calibrated, readable score per opportunity.

Unit (an "opportunity"): buyer B x CPV class C x half-year H, considered only if at least one rule
had a window overlapping H from a signal published BEFORE H started (a real forecast).
Label: B published a call in class C during H.

Features are plain yes/no facts ("an R1b contract-clock window covers H", "R7b rhythm agrees", ...)
plus how many distinct rule families agree. A logistic regression fitted on calibration half-years
turns them into points: +20 points = odds x2. Total points -> probability -> tier.
The tier threshold for the 95% target is chosen on calibration halves and then *checked* on test halves.
"""
from __future__ import annotations

import os
import sys

import duckdb
import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(__file__))
from harness import cpv_prefixes  # noqa: E402

ROOT = os.path.join(os.path.dirname(__file__), "..")
PDO = 20 / np.log(2)


def family(rule: str) -> str:
    return rule.split("_")[0]


def build_units(S: pd.DataFrame, comp: pd.DataFrame, k=4, start="2020-01-01", end=None) -> pd.DataFrame:
    """S: scored or raw predictions. comp: harness.comp (exploded calls). Returns one row per unit."""
    end = end or str(comp.pub_date.max().date())
    halves = pd.date_range(start, end, freq="6MS")
    H = pd.DataFrame({"h_start": halves[:-1], "h_end": halves[1:] - pd.Timedelta(days=1)})
    p = S[["rule", "buyer_key", "cpvs", "signal_date", "window_start", "window_end"]].copy()
    p["cpvk"] = p.cpvs.apply(lambda c: cpv_prefixes(c, k))
    p = p.explode("cpvk").dropna(subset=["cpvk"]).drop(columns="cpvs")
    p["fam"] = p.rule.astype(str)
    con = duckdb.connect()
    con.execute("SET memory_limit='4GB'")
    con.register("p", p)
    con.register("H", H)
    con.register("c", comp[["buyer_key", "cpvk", "pub_date"]])
    u = con.execute("""
      WITH act AS (
        SELECT p.buyer_key, p.cpvk, H.h_start, H.h_end, p.fam
        FROM p JOIN H ON p.window_start <= H.h_end AND p.window_end >= H.h_start AND p.signal_date < H.h_start),
      units AS (SELECT buyer_key, cpvk, h_start, any_value(h_end) h_end, list_distinct(list(fam)) AS rules
                FROM act GROUP BY 1, 2, 3)
      SELECT u.*, EXISTS (SELECT 1 FROM c WHERE c.buyer_key = u.buyer_key AND c.cpvk = u.cpvk
                          AND c.pub_date BETWEEN u.h_start AND u.h_end) AS label,
             (SELECT count(*) FROM c WHERE c.buyer_key = u.buyer_key AND c.cpvk = u.cpvk
                          AND c.pub_date < u.h_start AND c.pub_date >= u.h_start - INTERVAL 3 YEAR) AS past_calls_3y
      FROM units u
    """).df()
    return u


def features(u: pd.DataFrame, rules: list[str]) -> pd.DataFrame:
    X = pd.DataFrame(index=u.index)
    rs = u.rules.apply(set)
    for r in rules:
        X[f"has_{r}"] = rs.apply(lambda s, r=r: r in s).astype(int)
    fams = rs.apply(lambda s: len({family(x) for x in s}))
    X["families_2"] = (fams == 2).astype(int)
    X["families_3plus"] = (fams >= 3).astype(int)
    X["past_calls_1"] = (u.past_calls_3y == 1).astype(int)
    X["past_calls_2_3"] = u.past_calls_3y.between(2, 3).astype(int)
    X["past_calls_4plus"] = (u.past_calls_3y >= 4).astype(int)
    return X


def fit_and_report(u: pd.DataFrame, cal_end: pd.Timestamp, target=0.95, out_dir=None):
    from sklearn.linear_model import LogisticRegression
    rules = sorted({r for rs in u.rules for r in rs})
    X = features(u, rules)
    cal = u.h_end <= cal_end
    test = u.h_start > cal_end
    m = LogisticRegression(C=1.0, max_iter=2000)
    m.fit(X[cal], u.label[cal])
    pts = pd.Series(np.round(m.coef_[0] * PDO).astype(int), index=X.columns)
    base = int(round(m.intercept_[0] * PDO))
    u = u.assign(points=base + X.values @ pts.values, prob=m.predict_proba(X)[:, 1])

    # threshold chosen on calibration: smallest score whose calibration precision >= target
    c = u[cal].sort_values("points", ascending=False)
    c["cum_prec"] = c.label.cumsum() / np.arange(1, len(c) + 1)
    ok = c[c.cum_prec >= target]
    thr = ok.points.min() if len(ok) else c.points.max() + 1
    rep = []
    for name, part in (("calibration", u[cal]), ("test", u[test])):
        top = part[part.points >= thr]
        rep.append({"split": name, "units": len(part), "base_rate": part.label.mean(),
                    "top_tier_threshold_points": thr, "top_tier_units": len(top),
                    "top_tier_precision": top.label.mean() if len(top) else np.nan,
                    "top_tier_hits": int(top.label.sum())})
    # precision by points band on test (calibration curve)
    t = u[test].copy()
    t["band"] = pd.cut(t.points, bins=[-1e9, -40, -20, 0, 20, 40, 60, 80, 1e9])
    curve = t.groupby("band", observed=True).agg(units=("label", "size"), precision=("label", "mean"),
                                                 mean_prob=("prob", "mean"))
    card = pd.DataFrame({"feature": ["(base)"] + list(pts.index), "points": [base] + list(pts.values)})
    if out_dir:
        card.to_csv(os.path.join(out_dir, "scorecard_points.csv"), index=False)
        curve.to_csv(os.path.join(out_dir, "scorecard_curve_test.csv"))
        pd.DataFrame(rep).to_csv(os.path.join(out_dir, "scorecard_tiers.csv"), index=False)
        u.to_parquet(os.path.join(out_dir, "scorecard_units.parquet"), index=False)
    return card, pd.DataFrame(rep), curve, u
