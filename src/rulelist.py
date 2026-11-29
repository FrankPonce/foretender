"""99% tier: an interpretable rule list over explicit facts, selected on calibration, frozen, checked once on test.

Unit: one prediction from strict_eval (rule R0-R4 with a title). Target: strict hit (same buyer, same 5-digit CPV,
similar title, inside the window). Every feature is known at the alert date; nothing uses later notices.

Features (all yes/no):
  rule=*                      which rule fired
  end_explicit                contract end stated by the buyer (BT-537) rather than derived from a duration
  single_bid / no_competition limited observed competition at the last award
  framework                   the last award was a framework agreement
  renewal_stated              the evidence mentions renewals
  period_in_title             the signalling title names a contract period ("2022-2026", "2022 – 2026", "1.1.2022 do 31.12.2026")
  prior_same_object_k         the buyer tendered this same object (same cpv5 + similar title) k+ times in the 8 years
                              before the signal (k = 1, 2, 3)
  past_calls_*                calls in the class in the 3 years before the signal
  window_le_12m               window length <= 12 months
Search: every conjunction of 1-3 features with calibration support >= MIN_SUP. Keep a conjunction if its Wilson 95%
lower bound on calibration precision >= LB. The tier is the union of kept conjunctions (a prediction is in the tier
if any kept conjunction fires). Then test precision, test placebo precision (same subset), coverage, warning time.
Outputs: data/out/rulelist_rules.csv, rulelist_tier.csv, rulelist_tier_test.parquet
"""
import itertools
import os
import re
import sys

import duckdb
import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(__file__))
from harness import NOTICES  # noqa: E402

OUT = os.path.join(os.path.dirname(__file__), "..", "data", "out")
TARGET = float(os.environ.get("TARGET", "0.99"))
LB = float(os.environ.get("LB", "0.975"))
MIN_SUP = int(os.environ.get("MIN_SUP", "60"))
PERIOD = re.compile(r"(?:19|20)\d\d\s*[-–/]\s*(?:19|20)?\d\d\b|\d{1,2}\.\s?\d{1,2}\.\s?(?:19|20)\d\d\s*(?:do|to|bis|au|al|-|–)\s*\d{1,2}\.\s?\d{1,2}\.\s?(?:19|20)\d\d")


def wilson_lb(k, n, z=1.96):
    if n == 0:
        return 0.0
    p = k / n
    d = 1 + z * z / n
    return (p + z * z / (2 * n) - z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n))) / d


def prior_same_object(P):
    con = duckdb.connect()
    con.execute(f"SET memory_limit='{os.environ.get('DUCK_MEM', '150GB')}'; SET threads=32")
    con.register("p", P[["pred_id", "buyer_key", "signal_date", "title", "cpv5s", "source_procedure_id"]])
    con.execute(f"""CREATE TABLE c AS SELECT DISTINCT pub_no, buyer_key, pub_date, procedure_id, title, substr(cpv, 1, 5) AS cpv5
                    FROM (SELECT pub_no, buyer_key, pub_date, procedure_id, title, unnest(cpvs) AS cpv
                          FROM read_parquet('{NOTICES}') WHERE form_type = 'competition' AND buyer_key IS NOT NULL)
                    WHERE length(cpv) >= 5""")
    return con.execute("""
      WITH pc AS (SELECT pred_id, buyer_key, signal_date, title, source_procedure_id, unnest(cpv5s) AS cpv5 FROM p),
      j AS (SELECT pc.pred_id, c.pub_no,
              list_distinct(list_filter(regexp_split_to_array(lower(pc.title), '[^[:alnum:]]+'), lambda x: length(x) >= 4)) AS a,
              list_distinct(list_filter(regexp_split_to_array(lower(c.title), '[^[:alnum:]]+'), lambda x: length(x) >= 4)) AS b
            FROM pc JOIN c ON pc.buyer_key = c.buyer_key AND pc.cpv5 = c.cpv5
             AND c.pub_date < pc.signal_date AND c.pub_date >= pc.signal_date - INTERVAL 8 YEAR
             AND (pc.source_procedure_id IS NULL OR c.procedure_id IS NULL OR c.procedure_id <> pc.source_procedure_id))
      SELECT pred_id, count(DISTINCT pub_no) AS prior_same_object
      FROM j WHERE len(a) > 0 AND len(b) > 0
        AND len(list_intersect(a, b)) * 1.0 / len(list_distinct(list_concat(a, b))) >= 0.25
      GROUP BY 1""").df()


def features(P):
    ev = P.evidence.fillna("")
    X = pd.DataFrame(index=P.index)
    for r in sorted(P.rule.unique()):
        X[f"rule={r}"] = P.rule == r
    X["end_explicit"] = ev.str.contains("BT-537", regex=False)
    X["single_bid"] = P.bids_min == 1
    X["no_competition"] = P.rule.str.startswith("R1c")
    X["framework"] = P.framework.fillna(False).astype(bool)
    X["renewal_stated"] = ev.str.contains("renewal", case=False)
    X["period_in_title"] = P.title.fillna("").str.contains(PERIOD)
    for k in (1, 2, 3):
        X[f"prior_same_object_{k}+"] = P.prior_same_object >= k
    X["past_calls_0_1"] = P.past_calls_3y <= 1
    X["past_calls_2_7"] = P.past_calls_3y.between(2, 7)
    X["past_calls_8+"] = P.past_calls_3y >= 8
    for n_min in (3, 10):
        for r in (0.6, 0.8, 0.9):
            X[f"buyer_on_time_{int(r * 100)}%_of_{n_min}+"] = (P.track_n >= n_min) & (P.track_rate >= r)
    X["window_le_12m"] = (P.window_end - P.window_start).dt.days <= 366
    # two independent sources agree: the title's period ends in the year the contract is said to end
    yrs = P.title.fillna("").str.findall(r"(?:19|20)\d\d")
    end_y = pd.to_datetime(P.contract_end, errors="coerce").dt.year
    X["title_period_matches_end"] = [bool(y) and pd.notna(e) and int(y[-1]) == int(e) for y, e in zip(yrs, end_y)]
    X["other_rule_agrees"] = P.other_rule_agrees
    for d in ("66", "90", "60", "55", "09", "79", "50", "45", "72", "33", "34", "71", "48", "30", "15", "85"):
        X[f"cpv_div={d}"] = P.cpv_main.fillna("").str[:2] == d
    for c in P.buyer_country.value_counts().index[:14]:
        X[f"country={c}"] = P.buyer_country == c
    return X.astype(bool)


def main():
    P = pd.read_parquet(os.path.join(OUT, "strict_scored.parquet"))
    sc = pd.read_parquet(os.path.join(OUT, "scored.parquet"), columns=["pred_id", "cpvs"])
    P = P.merge(sc, on="pred_id", how="left")
    P["cpv5s"] = P.cpvs.apply(lambda c: sorted({x[:5] for x in c if isinstance(x, str) and len(x) >= 5}) if c is not None else [])
    P = P.merge(prior_same_object(P), on="pred_id", how="left")
    P["prior_same_object"] = P.prior_same_object.fillna(0).astype(int)
    con = duckdb.connect()
    con.execute(f"SET memory_limit='{os.environ.get('DUCK_MEM', '150GB')}'; SET threads=32")
    con.register("q", P[["pred_id", "rule", "buyer_key", "window_start", "window_end", "cpv5s"]])
    ag = con.execute("""
      WITH e AS (SELECT pred_id, split_part(rule, '_', 1) AS fam, buyer_key, window_start, window_end, unnest(cpv5s) AS cpv5 FROM q)
      SELECT DISTINCT a.pred_id FROM e a JOIN e b ON a.buyer_key = b.buyer_key AND a.cpv5 = b.cpv5
        AND substr(a.fam, 1, 2) <> substr(b.fam, 1, 2) AND a.window_start <= b.window_end AND b.window_start <= a.window_end""").df()
    P["other_rule_agrees"] = P.pred_id.isin(ag.pred_id)
    # buyer punctuality: of this buyer's earlier alerts (any rule) whose windows had CLOSED before this alert, how many were
    # followed by the same-object call inside the window. Uses nothing published after the alert date.
    P = P.reset_index(drop=True)
    tn, th = np.zeros(len(P)), np.zeros(len(P))
    for _, g in P.groupby("buyer_key", sort=False):
        g2 = g.sort_values("window_end")
        ends = g2.window_end.values
        cum = np.concatenate([[0], np.cumsum(g2.strict_hit.values.astype(int))])
        k = np.searchsorted(ends, g.alert_date.values, side="left")
        tn[g.index] = k
        th[g.index] = cum[k]
    P["track_n"], P["track_rate"] = tn, np.where(tn > 0, th / np.maximum(tn, 1), np.nan)
    X = features(P)
    cal, test = (P.split == "calibration").values, (P.split == "test").values
    tcol = os.environ.get("TARGET_COL", "strict_hit")  # strict_hit (same object) or class_hit (same buyer, CPV class)
    y = P[tcol].fillna(False).astype(bool).values
    print(f"calibration {cal.sum():,} (strict base {y[cal].mean():.3f}), test {test.sum():,} (strict base {y[test].mean():.3f})", flush=True)
    if os.environ.get("HISTORY_ONLY") == "1":  # comparison: buyer history, CPV and country only, no signal facts
        X = X[[c for c in X.columns if c.startswith(("past_calls", "prior_same_object", "cpv_div=", "country="))]]
    cols = list(X.columns)
    Xv = X.values
    kept, best = [], []
    tag = os.environ.get("TAG", "")
    for k in (1, 2, 3):
        for combo in itertools.combinations(range(len(cols)), k):
            names = [cols[i] for i in combo]
            if sum(n.startswith("rule=") for n in names) > 1 or sum(n.startswith("country=") for n in names) > 1 or sum(n.startswith("cpv_div=") for n in names) > 1:
                continue
            m = Xv[:, combo].all(axis=1)
            n_c = int((m & cal).sum())
            if n_c < MIN_SUP:
                continue
            h_c = int((m & cal & y).sum())
            lb = wilson_lb(h_c, n_c)
            if lb >= 0.9:
                best.append(dict(rule=" AND ".join(names), cal_support=n_c, cal_precision=h_c / n_c, cal_wilson_lb=lb))
            if h_c / n_c >= TARGET and lb >= LB:
                kept.append(dict(rule=" AND ".join(names), k=k, cal_support=n_c, cal_precision=h_c / n_c, cal_wilson_lb=lb,
                                 test_support=int((m & test).sum()), test_precision=(y[m & test].mean() if (m & test).any() else np.nan)))
    R = pd.DataFrame(kept)
    B = pd.DataFrame(best, columns=["rule", "cal_support", "cal_precision", "cal_wilson_lb"]).sort_values("cal_wilson_lb", ascending=False)
    B.head(60).to_csv(os.path.join(OUT, f"rulelist_best{tag}.csv"), index=False)
    print(B.head(25).round(4).to_string(index=False), flush=True)
    if R.empty:
        print("no conjunction reached the target on calibration")
        return
    R = R.sort_values(["cal_wilson_lb", "cal_support"], ascending=False)
    R.to_csv(os.path.join(OUT, f"rulelist_rules{tag}.csv"), index=False)
    print(R.head(40).round(4).to_string(index=False), flush=True)
    # greedy rule list: add rules in order of calibration lower bound, keep one only if the COMBINED tier still meets the
    # target (precision and Wilson lower bound) on calibration. Test is never looked at here.
    tier = np.zeros(len(P), bool)
    used = []
    for r in R.rule:
        cand = tier | X[r.split(" AND ")].all(axis=1).values
        n_c, h_c = int((cand & cal).sum()), int((cand & cal & y).sum())
        if n_c and h_c / n_c >= TARGET and wilson_lb(h_c, n_c) >= LB:
            tier = cand
            used.append(r)
    print(f"rule list keeps {len(used)} of {len(R)} rules:", flush=True)
    for r in used:
        print("  " + r, flush=True)
    pd.Series(used, name="rule").to_csv(os.path.join(OUT, f"rulelist_used{tag}.csv"), index=False)
    rows = []
    for name, mask in (("calibration", cal), ("test", test)):
        t = tier & mask
        sub = t & P.placebo_rate.notna().values
        rows.append(dict(split=name, predictions=int(mask.sum()), tier_predictions=int(t.sum()),
                         coverage=t.sum() / mask.sum(), tier_precision=y[t].mean(), tier_hits=int(y[t].sum()),
                         tier_wilson_lb=wilson_lb(int(y[t].sum()), int(t.sum())),
                         placebo_subset=int(sub.sum()), real_on_placebo_subset=y[sub].mean(),
                         placebo_precision=P.placebo_rate.values[sub].mean(),
                         unique_calls=P.loc[t & y, "strict_pub_no"].nunique(),
                         median_warning_days=P.loc[t & y, "warning_days"].median(),
                         hits_no_prior_pin=int((t & P.no_prior_pin.values).sum())))
    T = pd.DataFrame(rows)
    T["placebo_lift"] = T.real_on_placebo_subset / T.placebo_precision
    T.to_csv(os.path.join(OUT, f"rulelist_tier{tag}.csv"), index=False)
    pd.set_option("display.width", 250)
    print(T.round(4).to_string(index=False))
    P[tier & test].drop(columns=["cpvs", "cpv5s"]).to_parquet(os.path.join(OUT, f"rulelist_tier_test{tag}.parquet"), index=False)
    print(P[tier & test].rule.value_counts().to_string())


if __name__ == "__main__":
    main()
