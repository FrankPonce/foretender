"""What will change in the re-tender? Direction first, then magnitude.

Pairs: every strict hit links an old notice (the signal: an award or a call of the same object) to the new call.
  old value = awarded total value, else the estimate in the old notice; new value = the estimate in the new call.
  old / new duration in months from the notices.
Step 1, direction: up (> +10%), flat (within 10%), down (< -10%). Explicit cell rules fitted on calibration pairs:
  cell = years between the two notices (<3, 3-5, 5+) x CPV division (2 digits) x old-value source (award / estimate);
  a cell predicts its majority direction if that direction has >= MIN_SHARE of >= MIN_N calibration pairs, else abstains
  (falls back to years x value-source, then abstains). Baseline: always predict the overall calibration majority.
Step 2, magnitude (only where direction was predicted): new = old x the calibration median ratio of the cell.
  Baseline: new = old (same as last time). Metric: median |log ratio error|, share within +-25%.
Values above 20x or below 1/20 of each other are treated as typos and dropped. Same buyer, so same currency.
Outputs: data/out/change_rules.csv, change_eval.csv, change_examples.md
"""
import os
import sys

import duckdb
import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(__file__))
from harness import NOTICES  # noqa: E402

OUT = os.path.join(os.path.dirname(__file__), "..", "data", "out")
MIN_N, MIN_SHARE = int(os.environ.get("MIN_N", "30")), float(os.environ.get("MIN_SHARE", "0.6"))


def direction(r):
    return np.where(r > 1.10, "up", np.where(r < 0.90, "down", "flat"))


def main():
    P = pd.read_parquet(os.path.join(OUT, "strict_scored.parquet"),
                        columns=["split", "rule", "buyer_name", "buyer_country", "source_pub_no", "strict_pub_no",
                                 "strict_date", "signal_date", "strict_hit", "title", "strict_title", "cpv_main"])
    P = P[P.strict_hit].drop_duplicates(["source_pub_no", "strict_pub_no"])
    con = duckdb.connect()
    con.execute("SET memory_limit='60GB'")
    ids = pd.DataFrame({"pub_no": pd.concat([P.source_pub_no, P.strict_pub_no]).unique()})
    con.register("ids", ids)
    n = con.execute(f"""SELECT pub_no, form_type::VARCHAR AS form_type, est_value, total_value, duration_m_max
                        FROM read_parquet('{NOTICES}') JOIN ids USING (pub_no)""").df().set_index("pub_no")
    P["old_value"] = P.source_pub_no.map(n.total_value).fillna(P.source_pub_no.map(n.est_value))
    P["old_src"] = np.where(P.source_pub_no.map(n.total_value).notna(), "award", "estimate")
    P["new_value"] = P.strict_pub_no.map(n.est_value)
    P["old_dur"], P["new_dur"] = P.source_pub_no.map(n.duration_m_max), P.strict_pub_no.map(n.duration_m_max)
    P = P[(P.old_value > 1000) & (P.new_value > 1000)].copy()
    P["ratio"] = P.new_value / P.old_value
    P = P[(P.ratio < 20) & (P.ratio > 1 / 20)].copy()
    P["dir"] = direction(P.ratio.values)
    yrs = (P.strict_date - P.signal_date).dt.days / 365.25
    P["years"] = pd.cut(yrs, [-1, 3, 5, 100], labels=["<3y", "3-5y", "5y+"]).astype(str)
    P["div"] = P.cpv_main.fillna("").str[:2]
    cal, test = P[P.split == "calibration"], P[P.split == "test"]
    print(f"value pairs: calibration {len(cal):,}, test {len(test):,}", flush=True)
    print("calibration directions:", cal.dir.value_counts(normalize=True).round(3).to_dict(), flush=True)

    def table(keys):
        g = cal.groupby(keys).agg(n=("dir", "size"), up=("dir", lambda d: (d == "up").mean()),
                                  flat=("dir", lambda d: (d == "flat").mean()), down=("dir", lambda d: (d == "down").mean()),
                                  median_ratio=("ratio", "median")).reset_index()
        g["pred"] = g[["up", "flat", "down"]].idxmax(axis=1)
        g["share"] = g[["up", "flat", "down"]].max(axis=1)
        return g[(g.n >= MIN_N) & (g.share >= MIN_SHARE)]
    fine, coarse = table(["years", "div", "old_src"]), table(["years", "old_src"])
    R = pd.concat([fine.assign(level="years x CPV division x value source"), coarse.assign(level="years x value source")])
    R.to_csv(os.path.join(OUT, "change_rules.csv"), index=False)
    t = test.merge(fine[["years", "div", "old_src", "pred", "median_ratio"]], on=["years", "div", "old_src"], how="left")
    t2 = test.merge(coarse[["years", "old_src", "pred", "median_ratio"]], on=["years", "old_src"], how="left")
    t["pred"] = t.pred.fillna(pd.Series(t2.pred.values, index=t.index))
    t["median_ratio"] = t.median_ratio.fillna(pd.Series(t2.median_ratio.values, index=t.index))
    maj = cal.dir.value_counts().idxmax()
    cov = t.pred.notna()
    tc = t[cov]
    lerr = np.abs(np.log(tc.new_value / (tc.old_value * tc.median_ratio)))
    lbase = np.abs(np.log(tc.new_value / tc.old_value))
    E = pd.DataFrame([
        dict(metric="test pairs", value=len(t)),
        dict(metric="direction: share with a prediction (no abstention)", value=cov.mean()),
        dict(metric="direction accuracy, rules (where predicted)", value=(tc.pred == tc.dir).mean()),
        dict(metric=f"direction accuracy, always '{maj}' (same pairs)", value=(tc.dir == maj).mean()),
        dict(metric="direction accuracy, always 'flat' (same pairs)", value=(tc.dir == "flat").mean()),
        dict(metric="magnitude: median |log error|, rules", value=float(np.median(lerr))),
        dict(metric="magnitude: median |log error|, same value as last time", value=float(np.median(lbase))),
        dict(metric="magnitude: within +-25%, rules", value=float((lerr < np.log(1.25)).mean())),
        dict(metric="magnitude: within +-25%, same value as last time", value=float((lbase < np.log(1.25)).mean())),
        dict(metric="test: share of re-tenders larger by >10%", value=(t.dir == "up").mean()),
        dict(metric="test: median new/old value ratio", value=float(t.ratio.median())),
        dict(metric="test: duration longer / same / shorter",
             value=f"{(t.new_dur > t.old_dur).mean():.2f} / {(t.new_dur == t.old_dur).mean():.2f} / {(t.new_dur < t.old_dur).mean():.2f}"),
    ])
    E.to_csv(os.path.join(OUT, "change_eval.csv"), index=False)
    pd.set_option("display.width", 200)
    print(E.to_string(index=False))
    print(R.sort_values("n", ascending=False).head(25).round(3).to_string(index=False))
    ex = tc[(tc.pred == tc.dir) & (tc.dir == "up")].assign(ratio=lambda d: d.ratio.round(2)).sort_values("ratio", ascending=False)
    L = ["# Change examples (test pairs, direction predicted correctly)", ""]
    for r in ex.head(15).itertuples():
        L.append(f"- {r.buyer_name} ({r.buyer_country}): \"{str(r.title)[:90]}\" {r.source_pub_no} value {r.old_value:,.0f} -> "
                 f"{r.strict_pub_no} estimate {r.new_value:,.0f} (x{r.ratio}); rule said {r.pred}, x{r.median_ratio:.2f}")
    open(os.path.join(OUT, "change_examples.md"), "w", encoding="utf-8").write("\n".join(L))


if __name__ == "__main__":
    main()
