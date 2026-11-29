"""What changes in the re-tender, v2: like-for-like pairs, facts known at alert time, small readable models.

Pairs: every strict hit (same buyer, same 5-digit CPV, similar title) whose OLD procedure has a call with an estimated value
and whose NEW call states an estimate. Estimate vs estimate, so award-vs-estimate artefacts are gone.
Target: direction of new/old estimate (up > +10%, flat, down < -10%), then the size (log ratio).
Features, all known at the alert date (never the new call's own fields):
  years from the old call to the alert; old estimate (log); old duration; bids at the last award; framework; DPS; lots;
  renewals allowed; options described; EU funds; recurrence flagged; modifications of the old procedure published before
  the alert and whether any raised the value by >5% over the award; the buyer's own record (median log ratio and count of its
  earlier pairs whose new call came before this alert); CPV division; country.
Models, selected on calibration only (fit on pairs with alert < 2024-01-01, validate on the rest of calibration):
  majority class; buyer-record rule; decision trees (depth 2-5); multinomial logistic regression. The chosen model is refit on all
  calibration pairs and scored once on test. Size: regression trees vs "same value as last time".
Outputs: data/out/change2_eval.csv, change2_tree.txt, change2_pairs.parquet
"""
import os
import sys

import duckdb
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.tree import DecisionTreeClassifier, DecisionTreeRegressor, export_text

sys.path.insert(0, os.path.dirname(__file__))
from harness import NOTICES  # noqa: E402

OUT = os.path.join(os.path.dirname(__file__), "..", "data", "out")
SPLIT_IN_CAL = pd.Timestamp("2024-01-01")


def build_pairs():
    S = pd.read_parquet(os.path.join(OUT, "strict_scored.parquet"),
                        columns=["split", "rule", "buyer_key", "buyer_name", "buyer_country", "source_pub_no", "strict_pub_no",
                                 "strict_date", "alert_date", "strict_hit", "cpv_main", "title", "strict_title"])
    S = S[S.strict_hit].sort_values("alert_date").drop_duplicates(["source_pub_no", "strict_pub_no"])
    con = duckdb.connect()
    con.execute("SET memory_limit='100GB'; SET threads=16")
    con.execute(f"""CREATE TABLE n AS SELECT pub_no, form_type::VARCHAR AS form_type, pub_date, procedure_id, est_value, total_value,
                      duration_m_max, bids_min, framework, dps, n_lots, max_renewals, option_desc, eu_funds, recurrent
                    FROM read_parquet('{NOTICES}')""")
    con.register("s", S[["source_pub_no", "strict_pub_no", "alert_date"]])
    F = con.execute("""
      WITH src AS (SELECT s.*, n.procedure_id AS pid FROM s JOIN n ON n.pub_no = s.source_pub_no),
      oldcall AS (SELECT procedure_id AS pid, arg_max(est_value, est_value) AS old_est, min(pub_date) AS old_call_date,
                         max(duration_m_max) AS old_dur, bool_or(framework) AS framework, bool_or(dps) AS dps,
                         max(n_lots) AS n_lots, max(max_renewals) AS max_renewals,
                         bool_or(option_desc IS NOT NULL AND length(option_desc) > 3) AS options_described,
                         bool_or(eu_funds) AS eu_funds, bool_or(recurrent) AS recurrent
                  FROM n WHERE form_type = 'competition' AND procedure_id IS NOT NULL AND est_value > 1000 GROUP BY 1),
      award AS (SELECT procedure_id AS pid, max(total_value) AS award_total, min(bids_min) AS bids
                FROM n WHERE form_type = 'result' AND procedure_id IS NOT NULL GROUP BY 1),
      mods AS (SELECT src.source_pub_no, src.strict_pub_no, count(m.pub_no) AS n_mods, max(m.total_value) AS mod_total
               FROM src JOIN n m ON m.procedure_id = src.pid AND m.form_type = 'cont-modif' AND m.pub_date < src.alert_date
               GROUP BY 1, 2)
      SELECT src.source_pub_no, src.strict_pub_no, oldcall.*, award.award_total, award.bids, mods.n_mods, mods.mod_total,
             nn.est_value AS new_est
      FROM src JOIN oldcall USING (pid) LEFT JOIN award USING (pid)
      LEFT JOIN mods USING (source_pub_no, strict_pub_no)
      JOIN n nn ON nn.pub_no = src.strict_pub_no""").df()
    P = S.merge(F, on=["source_pub_no", "strict_pub_no"])
    P = P[(P.new_est > 1000) & (P.old_est > 1000)].copy()
    P["log_ratio"] = np.log(P.new_est / P.old_est)
    P = P[P.log_ratio.abs() < np.log(20)].copy()
    P["dir"] = np.where(P.log_ratio > np.log(1.10), "up", np.where(P.log_ratio < np.log(0.90), "down", "flat"))
    P["years"] = (P.alert_date - P.old_call_date).dt.days / 365.25
    P["log_old_est"] = np.log10(P.old_est)
    P["n_mods"] = P.n_mods.fillna(0)
    P["mod_raised_value"] = (P.mod_total > 1.05 * P.award_total).fillna(False).astype(int)
    P["award_below_est"] = (P.award_total < 0.9 * P.old_est).fillna(False).astype(int)
    # buyer's own record: earlier pairs of the same buyer whose new call was published before this alert
    P = P.sort_values("alert_date").reset_index(drop=True)
    med, cnt = [], []
    hist = {}
    for r in P.itertuples():
        h = [lr for d, lr in hist.get(r.buyer_key, []) if d < r.alert_date]
        med.append(np.median(h) if h else np.nan)
        cnt.append(len(h))
        hist.setdefault(r.buyer_key, []).append((r.strict_date, r.log_ratio))
    P["buyer_med_log_ratio"], P["buyer_pairs"] = med, cnt
    return P


def features(P, top_div, top_cty):
    X = pd.DataFrame({
        "years_old_call_to_alert": P.years, "log10_old_estimate": P.log_old_est, "old_duration_m": P.old_dur.fillna(-1),
        "bids_last_award": P.bids.fillna(-1), "framework": P.framework.fillna(False).astype(int), "dps": P.dps.fillna(False).astype(int),
        "lots": P.n_lots.fillna(1), "renewals_allowed": (P.max_renewals.fillna(0) > 0).astype(int),
        "options_described": P.options_described.fillna(False).astype(int), "eu_funds": P.eu_funds.fillna(False).astype(int),
        "recurrent": P.recurrent.fillna(False).astype(int), "n_modifications": P.n_mods,
        "modification_raised_value": P.mod_raised_value, "award_below_estimate": P.award_below_est,
        "buyer_median_change": P.buyer_med_log_ratio.fillna(0), "buyer_pairs": P.buyer_pairs})
    for d in top_div:
        X[f"cpv_{d}"] = (P.cpv_main.fillna("").str[:2] == d).astype(int)
    for c in top_cty:
        X[f"country_{c}"] = (P.buyer_country == c).astype(int)
    return X


def main():
    P = build_pairs()
    P.to_parquet(os.path.join(OUT, "change2_pairs.parquet"), index=False)
    cal, test = P[P.split == "calibration"], P[P.split == "test"]
    print(f"like-for-like pairs: calibration {len(cal):,}, test {len(test):,}", flush=True)
    print("test directions:", test.dir.value_counts(normalize=True).round(3).to_dict(), flush=True)
    top_div = cal.cpv_main.fillna("").str[:2].value_counts().index[:15]
    top_cty = cal.buyer_country.value_counts().index[:12]
    Xc, Xt = features(cal, top_div, top_cty), features(test, top_div, top_cty)
    fit_m = (cal.alert_date < SPLIT_IN_CAL).values
    rows = []
    maj = cal.dir.value_counts().idxmax()

    def buyer_rule(D):
        b = D.buyer_med_log_ratio
        return np.where(D.buyer_pairs >= 2, np.where(b > np.log(1.10), "up", np.where(b < np.log(0.90), "down", "flat")), maj)
    cands = {"majority": None, "buyer_record": None}
    for d in (2, 3, 4, 5):
        for leaf in (100, 300):
            cands[f"tree_d{d}_leaf{leaf}"] = DecisionTreeClassifier(max_depth=d, min_samples_leaf=leaf, random_state=0)
    cands["logistic"] = LogisticRegression(max_iter=3000, C=0.5)
    val = {}
    for name, m in cands.items():
        if name == "majority":
            pv = np.full((~fit_m).sum(), maj)
        elif name == "buyer_record":
            pv = buyer_rule(cal[~fit_m])
        else:
            m.fit(Xc[fit_m], cal.dir[fit_m])
            pv = m.predict(Xc[~fit_m])
        val[name] = (pv == cal.dir[~fit_m].values).mean()
    best = max((k for k in val if k not in ("majority", "buyer_record")), key=val.get)
    print("validation accuracy:", {k: round(v, 3) for k, v in val.items()}, "-> chosen", best, flush=True)
    m = cands[best]
    m.fit(Xc, cal.dir)
    pt = m.predict(Xt)
    proba = m.predict_proba(Xt).max(axis=1)
    conf = proba >= 0.6
    rows += [dict(metric="test pairs", value=len(test)),
             dict(metric="always majority ('%s')" % maj, value=(test.dir == maj).mean()),
             dict(metric="buyer's own record", value=(buyer_rule(test) == test.dir.values).mean()),
             dict(metric=f"model ({best}), all test pairs", value=(pt == test.dir.values).mean()),
             dict(metric="model, confident (p >= 0.6): share of pairs", value=conf.mean()),
             dict(metric="model, confident (p >= 0.6): accuracy", value=(pt[conf] == test.dir.values[conf]).mean()),
             dict(metric="majority on the same confident pairs", value=(test.dir.values[conf] == maj).mean())]
    for cls in ("up", "flat", "down"):
        sel = pt == cls
        rows.append(dict(metric=f"precision when model says '{cls}'", value=(test.dir.values[sel] == cls).mean() if sel.any() else np.nan))
    # size
    rg = DecisionTreeRegressor(max_depth=4, min_samples_leaf=300, random_state=0).fit(Xc, cal.log_ratio)
    e_m = np.abs(rg.predict(Xt) - test.log_ratio.values)
    e_0 = np.abs(test.log_ratio.values)
    rows += [dict(metric="size: median |log error|, tree", value=float(np.median(e_m))),
             dict(metric="size: median |log error|, same as last time", value=float(np.median(e_0))),
             dict(metric="size: within +-25%, tree", value=float((e_m < np.log(1.25)).mean())),
             dict(metric="size: within +-25%, same as last time", value=float((e_0 < np.log(1.25)).mean()))]
    E = pd.DataFrame(rows)
    E.to_csv(os.path.join(OUT, "change2_eval.csv"), index=False)
    pd.set_option("display.width", 200)
    print(E.to_string(index=False))
    txt = export_text(m, feature_names=list(Xc.columns), max_depth=5) if hasattr(m, "tree_") else \
        "\n".join(f"{c}: " + ", ".join(f"{f}={w:+.2f}" for f, w in sorted(zip(Xc.columns, coef), key=lambda z: -abs(z[1]))[:8])
                  for c, coef in zip(m.classes_, m.coef_))
    open(os.path.join(OUT, "change2_tree.txt"), "w", encoding="utf-8").write(txt + "\n\nSIZE TREE\n" + export_text(rg, feature_names=list(Xc.columns)))
    print(txt[:3000])
    imp = pd.Series(getattr(m, "feature_importances_", np.zeros(len(Xc.columns))), index=Xc.columns).sort_values(ascending=False)
    print(imp.head(10).round(3).to_string())
    mr = test[test.mod_raised_value == 1]
    print(f"\ntest pairs whose old contract was topped up by a modification: {len(mr)}; share up {(mr.dir == 'up').mean():.3f} "
          f"vs {(test.dir == 'up').mean():.3f} overall")


if __name__ == "__main__":
    main()
