"""Scorecard v2: finer buyer-history features, a history-only baseline card, and a rare-pair card.

Reads data/out/scorecard_units.parquet (buyer x CPV4 x half-year units, from scorecard.build_units) and the
calls in data/ted/notices.parquet. Every feature is a yes/no fact known before the half-year starts.

Three cards, all fitted on calibration half-years (h_end <= CAL_END) and judged on test half-years:
  history  only the buyer's own call history (what a naive "they always buy this" forecast knows)
  full     history + every rule signal
  rare     full features, fitted and judged only on rare pairs (<= 1 call in the 3 previous years)
For each card the top tier is the lowest score whose calibration precision is >= TARGET; the threshold is
frozen and applied to test. We also report the history card's precision at the full card's test coverage,
which is the honest answer to "what do the signals add?".
Outputs: data/out/scorecard2_{points,tiers,curve}.csv
"""
import os
import sys

import duckdb
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression

sys.path.insert(0, os.path.dirname(__file__))
from harness import NOTICES  # noqa: E402

ROOT = os.path.join(os.path.dirname(__file__), "..")
OUT = os.path.join(ROOT, "data", "out")
CAL_END = pd.Timestamp(os.environ.get("CAL_END", "2025-05-31"))
TARGET = float(os.environ.get("TARGET", "0.95"))
PDO = 20 / np.log(2)


def history(u: pd.DataFrame) -> pd.DataFrame:
    con = duckdb.connect()
    con.execute(f"SET memory_limit='{os.environ.get('DUCK_MEM', '100GB')}'")
    con.execute(f"""CREATE TABLE c AS
        SELECT DISTINCT buyer_key, substr(cpv, 1, 4) AS cpvk,
               make_date(year(pub_date), CASE WHEN month(pub_date) <= 6 THEN 1 ELSE 7 END, 1) AS h
        FROM (SELECT buyer_key, pub_date, unnest(cpvs) AS cpv FROM read_parquet('{NOTICES}')
              WHERE form_type = 'competition' AND buyer_key IS NOT NULL)
        WHERE length(cpv) >= 4""")
    con.register("u", u[["buyer_key", "cpvk", "h_start"]].drop_duplicates())
    h = con.execute("""
        SELECT u.buyer_key, u.cpvk, u.h_start,
          count(*) FILTER (WHERE c.h >= u.h_start - INTERVAL 24 MONTH) AS halves_last4,
          bool_or(c.h = u.h_start - INTERVAL 6 MONTH)  AS called_prev_half,
          bool_or(c.h = u.h_start - INTERVAL 12 MONTH) AS called_same_half_last_year,
          bool_or(c.h = u.h_start - INTERVAL 24 MONTH) AS called_same_half_2y_ago
        FROM u LEFT JOIN c ON c.buyer_key = u.buyer_key AND c.cpvk = u.cpvk
          AND c.h < u.h_start AND c.h >= u.h_start - INTERVAL 24 MONTH
        GROUP BY 1, 2, 3""").df()
    u = u.merge(h, on=["buyer_key", "cpvk", "h_start"], how="left")
    for c in ("called_prev_half", "called_same_half_last_year", "called_same_half_2y_ago"):
        u[c] = u[c].fillna(False).astype(bool)
    u["halves_last4"] = u.halves_last4.fillna(0).astype(int)
    return u


def hist_features(u):
    X = pd.DataFrame(index=u.index)
    pc = u.past_calls_3y
    X["past_calls_1"] = (pc == 1).astype(int)
    X["past_calls_2_3"] = pc.between(2, 3).astype(int)
    X["past_calls_4_7"] = pc.between(4, 7).astype(int)
    X["past_calls_8_15"] = pc.between(8, 15).astype(int)
    X["past_calls_16plus"] = (pc >= 16).astype(int)
    for k in (1, 2, 3, 4):
        X[f"active_halves_{k}of4"] = (u.halves_last4 == k).astype(int)
    X["called_prev_half"] = u.called_prev_half.astype(int)
    X["called_same_half_last_year"] = u.called_same_half_last_year.astype(int)
    X["called_same_half_2y_ago"] = u.called_same_half_2y_ago.astype(int)
    return X


def full_features(u, rules):
    X = hist_features(u)
    rs = u.rules.apply(set)
    for r in rules:
        X[f"has_{r}"] = rs.apply(lambda s, r=r: r in s).astype(int)
    fams = rs.apply(lambda s: len({x.split("_")[0] for x in s}))
    X["families_2"] = (fams == 2).astype(int)
    X["families_3plus"] = (fams >= 3).astype(int)
    return X


def fit(name, u, X):
    cal, test = (u.h_end <= CAL_END).values, (u.h_start > CAL_END).values
    m = LogisticRegression(C=1.0, max_iter=3000).fit(X[cal], u.label[cal])
    pts = np.round(m.coef_[0] * PDO).astype(int)
    base = int(round(m.intercept_[0] * PDO))
    points = base + X.values @ pts
    c = pd.DataFrame({"points": points[cal], "label": u.label.values[cal]})
    # precision of each points level and above, from the top down
    g = c.groupby("points").label.agg(["sum", "size"]).sort_index(ascending=False).cumsum()
    g["prec"] = g["sum"] / g["size"]
    ok = g[(g.prec >= TARGET) & (g["size"] >= 30)]
    thr = int(ok.index.min()) if len(ok) else int(c.points.max()) + 1
    rows = []
    for split, mask in (("calibration", cal), ("test", test)):
        top = (points >= thr) & mask
        rows.append(dict(card=name, split=split, units=int(mask.sum()), base_rate=u.label[mask].mean(),
                         threshold=thr, top_units=int(top.sum()), top_hits=int(u.label[top].sum()),
                         top_precision=u.label[top].mean() if top.any() else np.nan))
    t = pd.DataFrame({"points": points[test], "label": u.label.values[test]})
    t["band"] = pd.cut(t.points, bins=[-1e9, -40, -20, 0, 20, 40, 60, 80, 100, 1e9])
    curve = t.groupby("band", observed=True).label.agg(units="size", precision="mean").reset_index()
    curve.insert(0, "card", name)
    card = pd.DataFrame({"card": name, "feature": ["(base)"] + list(X.columns), "points": [base] + list(pts)})
    return card, rows, curve, points


def main():
    u = pd.read_parquet(os.path.join(OUT, "scorecard_units.parquet")).drop(columns=["points", "prob"], errors="ignore")
    u["rules"] = u.rules.apply(list)
    u = history(u)
    rules = sorted({r for rs in u.rules for r in rs})
    cards, tiers, curves = [], [], []

    Xh = hist_features(u)
    ch, rh, cuh, ph = fit("history", u, Xh)
    Xf = full_features(u, rules)
    cf, rf, cuf, pf = fit("full", u, Xf)
    cards += [ch, cf]; tiers += rh + rf; curves += [cuh, cuf]

    # same-coverage comparison on test: take the history card's top-N where N = full card's top-tier test size
    test = (u.h_start > CAL_END).values
    n_top = rf[1]["top_units"]
    if n_top:
        order = np.argsort(-ph[test], kind="stable")[:n_top]
        tiers.append(dict(card="history_at_full_coverage", split="test", units=int(test.sum()),
                          base_rate=u.label[test].mean(), threshold=np.nan, top_units=n_top,
                          top_hits=int(u.label.values[test][order].sum()),
                          top_precision=u.label.values[test][order].mean()))

    # precision at top-N (equal coverage) for each card, on both splits
    cal = (u.h_end <= CAL_END).values
    at = []
    for split, mask in (("calibration", cal), ("test", test)):
        lab = u.label.values[mask]
        for card, pts in (("history", ph[mask]), ("full", pf[mask])):
            o = np.argsort(-pts, kind="stable")
            for N in (100, 300, 1000, 3000, 10000, 30000):
                at.append(dict(split=split, card=card, top_n=N, precision=lab[o[:N]].mean(), min_points=pts[o[N - 1]]))
    A = pd.DataFrame(at)
    A.to_csv(os.path.join(OUT, "scorecard2_precision_at_n.csv"), index=False)
    print(A.pivot_table(index=["split", "top_n"], columns="card", values="precision").round(3).to_string())

    r = u[u.past_calls_3y <= 1].reset_index(drop=True)
    Xr = full_features(r, rules).drop(columns=[c for c in Xh.columns if c.startswith("past_calls_") and c != "past_calls_1"])
    cr, rr, cur, _ = fit("rare", r, Xr)
    cards.append(cr); tiers += rr; curves.append(cur)

    pd.concat(cards).to_csv(os.path.join(OUT, "scorecard2_points.csv"), index=False)
    T = pd.DataFrame(tiers); T.to_csv(os.path.join(OUT, "scorecard2_tiers.csv"), index=False)
    C = pd.concat(curves); C.to_csv(os.path.join(OUT, "scorecard2_curve.csv"), index=False)
    pd.set_option("display.width", 200)
    print(pd.concat(cards).to_string(index=False)); print(T.round(3).to_string(index=False)); print(C.round(3).to_string(index=False))


if __name__ == "__main__":
    main()
