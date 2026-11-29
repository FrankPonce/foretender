"""R5: mine demand cascades ("after a buyer first buys A, it soon tenders B") from notice history.

Design (self-controlled, so big buyers that tender everything all the time do not fool us):
  anchor      the FIRST award/call of a buyer in CPV class A (5 digits) inside the mining period
  follows     the buyer publishes a call in CPV class B (4 digits, different CPV division than A)
              between LAG_LO and LAG_HI days after the anchor
  confidence  share of buyers whose A-anchor is followed by B
  control     for the same buyers, share of their OTHER first-time anchors that are followed by B
  lift        confidence / control
A rule survives with >= MIN_BUYERS buyers, lift >= MIN_LIFT and confidence >= MIN_CONF.
Mining sees antecedents up to `train_end - LAG_HI` and calls up to `train_end` only.
"""
from __future__ import annotations

import duckdb
import numpy as np
import pandas as pd

from harness import PRED_COLS

A_K, B_K = 5, 4
LAG_LO, LAG_HI = 30, 730
import os
MIN_BUYERS = int(os.environ.get("CASCADE_MIN_BUYERS", 8))
MIN_LIFT = float(os.environ.get("CASCADE_MIN_LIFT", 3.0))
MIN_CONF = float(os.environ.get("CASCADE_MIN_CONF", 0.05))


def _events(n: pd.DataFrame, k: int, forms) -> pd.DataFrame:
    x = n[n.form_type.isin(forms)][["buyer_key", "pub_date", "pub_no", "cpvs", "form_type", "title"]].copy()
    x["c"] = x.cpvs.apply(lambda cs: sorted({c[:k] for c in cs if isinstance(c, str) and len(c) >= k}))
    x = x.explode("c").dropna(subset=["c", "buyer_key"])
    return x.drop(columns="cpvs")


def mine(n: pd.DataFrame, train_end: pd.Timestamp, mine_start: pd.Timestamp | None = None) -> pd.DataFrame:
    a = _events(n[n.pub_date <= train_end - pd.Timedelta(days=LAG_HI)], A_K, ["result", "competition"])
    if mine_start is not None:
        a = a[a.pub_date >= mine_start]
    a = a.sort_values("pub_date").drop_duplicates(["buyer_key", "c"])  # first time per buyer x class
    b = _events(n[n.pub_date <= train_end], B_K, ["competition"])[["buyer_key", "pub_date", "c"]].drop_duplicates()
    con = duckdb.connect()
    con.execute("SET memory_limit='4GB'; SET threads=8; SET preserve_insertion_order=false;")
    con.register("a_df", a[["buyer_key", "pub_date", "c"]])
    con.register("b_df", b)
    con.execute("CREATE TEMP TABLE a AS SELECT * FROM a_df")
    con.execute("CREATE TEMP TABLE b AS SELECT * FROM b_df")
    con.execute(f"""
      CREATE TEMP TABLE f AS   -- anchor (buyer, A) -> set of B classes that followed, with lag
      SELECT a.buyer_key, a.c AS ca, b.c AS cb, min(datediff('day', a.pub_date, b.pub_date)) AS lag
      FROM a JOIN b ON a.buyer_key = b.buyer_key
       AND b.pub_date BETWEEN a.pub_date + INTERVAL {LAG_LO} DAY AND a.pub_date + INTERVAL {LAG_HI} DAY
       AND substr(a.c, 1, 2) <> substr(b.c, 1, 2)
      GROUP BY 1, 2, 3""")
    con.execute("CREATE TEMP TABLE na AS SELECT buyer_key, count(*) AS n_anchor FROM a GROUP BY 1")
    con.execute("CREATE TEMP TABLE fb AS SELECT buyer_key, cb, count(*) AS n_follow FROM f GROUP BY 1, 2")
    r = con.execute(f"""
      WITH pos AS (
        SELECT ca, cb, count(*) AS buyers_follow, quantile_cont(lag, 0.25) AS lag_q25,
               median(lag) AS lag_med, quantile_cont(lag, 0.75) AS lag_q75
        FROM f GROUP BY 1, 2 HAVING count(*) >= {MIN_BUYERS}),
      n_a AS (SELECT c AS ca, count(*) AS n_buyers FROM a GROUP BY 1),
      ctrl_n AS (SELECT a.c AS ca, sum(na.n_anchor - 1) AS n_ctrl FROM a JOIN na USING (buyer_key) GROUP BY 1),
      ctrl_f AS (
        SELECT p.ca, p.cb, sum(fb.n_follow) - p.buyers_follow AS n_ctrl_follow
        FROM pos p JOIN a ON a.c = p.ca JOIN fb ON fb.buyer_key = a.buyer_key AND fb.cb = p.cb
        GROUP BY p.ca, p.cb, p.buyers_follow)
      SELECT pos.*, n_a.n_buyers, ctrl_n.n_ctrl, coalesce(ctrl_f.n_ctrl_follow, 0) AS n_ctrl_follow
      FROM pos JOIN n_a USING (ca) JOIN ctrl_n USING (ca) LEFT JOIN ctrl_f USING (ca, cb)
    """).df()
    r["confidence"] = r.buyers_follow / r.n_buyers
    r["control"] = (r.n_ctrl_follow + 1) / (r.n_ctrl + 2)  # Laplace-smoothed
    r["lift"] = r.confidence / r.control
    keep = (r.lift >= MIN_LIFT) & (r.confidence >= MIN_CONF)
    return r[keep].sort_values(["lift", "buyers_follow"], ascending=False).reset_index(drop=True)


def apply_rules(n: pd.DataFrame, rules: pd.DataFrame, after: pd.Timestamp, labels: dict | None = None) -> pd.DataFrame:
    """Fire every mined rule on antecedents published after `after` (out-of-sample).
    Like mining, only a buyer's first A event (since `after`) fires, so one purchase = one prediction."""
    labels = labels or {}
    a = _events(n[n.pub_date > after], A_K, ["result", "competition"])
    a = a.sort_values("pub_date").drop_duplicates(["buyer_key", "c"])
    a = a.merge(rules[["ca", "cb", "lag_q25", "lag_q75", "lift", "confidence", "buyers_follow"]],
                left_on="c", right_on="ca")
    if a.empty:
        return pd.DataFrame(columns=PRED_COLS)
    a["window_start"] = a.pub_date + pd.to_timedelta(np.maximum(a.lag_q25 * 0.5, LAG_LO), unit="D")
    a["window_end"] = a.pub_date + pd.to_timedelta(np.minimum(a.lag_q75 * 1.5, LAG_HI), unit="D")
    a["cpvs"] = a.cb.apply(lambda c: [c])
    a["rule"] = "R5_cascade"
    la, lb = a.ca.map(labels).fillna(""), a.cb.map(labels).fillna("")
    a["evidence"] = (a.form_type.astype(str) + " " + a.pub_no + " (" + a.pub_date.dt.strftime("%Y-%m-%d") + ") in CPV "
                     + a.ca + " " + la + " -> mined rule: buyers then tender CPV " + a.cb + " " + lb
                     + " (seen at " + a.buyers_follow.astype(str) + " buyers, conf " + (a.confidence * 100).round().astype(int).astype(str)
                     + "%, lift " + a.lift.round(1).astype(str) + "x, typical lag " + a.lag_q25.round().astype(int).astype(str)
                     + "-" + a.lag_q75.round().astype(int).astype(str) + " days)")
    a = a.rename(columns={"pub_date": "signal_date", "pub_no": "source_pub_no"})
    a["source_procedure_id"] = None
    a["cascade_rule"] = a.ca + "->" + a.cb
    return a[PRED_COLS + ["cascade_rule", "title"]].reset_index(drop=True)
