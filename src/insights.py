"""Headline insights for the write-up, each computed from the scored data (test period unless stated).

1. Value flagged early: estimated EUR value of distinct same-object calls caught by rules R1-R4 that had no PIN from the buyer
   in that class in the 2 years before. Euro-area buyers only (the parser keeps no currency); values above EUR 1bn per notice treated as typos.
2. Single-bid re-tenders: for same-object re-tenders whose new procedure has an award notice, the number of bids and whether a
   previous winner won again, split by whether the old award had a single bid.
3. Clockwork buyers: buyers whose earlier alerts were followed by the same-object call on time >= 90% of at least 10 times.
4. The declared-date field: share of call notices that fill in "estimated timing of further notices" (BT-95 / R2 VI.1).
Output: data/out/insights.csv (+ clockwork_buyers.csv)
"""
import os
import re
import sys

import duckdb
import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(__file__))
from harness import NOTICES  # noqa: E402

OUT = os.path.join(os.path.dirname(__file__), "..", "data", "out")


def names(x):
    if x is None or (isinstance(x, float) and np.isnan(x)):
        return set()
    items = list(x) if not isinstance(x, str) else re.split(r"[;,|]", x)
    return {re.sub(r"[^a-z0-9]", "", str(i).lower())[:25] for i in items if str(i).strip()} - {""}


def main():
    con = duckdb.connect()
    con.execute("SET memory_limit='150GB'; SET threads=32")
    S = pd.read_parquet(os.path.join(OUT, "strict_scored.parquet"),
                        columns=["split", "rule", "buyer_key", "buyer_name", "buyer_country", "source_pub_no", "strict_pub_no",
                                 "strict_hit", "no_prior_pin", "alert_date", "window_end", "bids_min"])
    rows = []
    # 1. value flagged early
    t = S[(S.split == "test") & S.strict_hit & S.rule.str.match(r"R[1-4]")]
    calls = pd.DataFrame({"pub_no": t[t.no_prior_pin].strict_pub_no.unique()})
    con.register("calls", calls)
    v = con.execute(f"""SELECT n.pub_no, n.est_value, n.buyer_country FROM read_parquet('{NOTICES}') n JOIN calls USING (pub_no)""").df()
    # the parser does not keep the currency, so count only buyers in euro-area countries (values there are in EUR)
    EURO = {"AUT", "BEL", "HRV", "CYP", "EST", "FIN", "FRA", "DEU", "GRC", "IRL", "ITA", "LVA", "LTU", "LUX", "MLT", "NLD",
            "PRT", "SVK", "SVN", "ESP"}
    eur = v[v.buyer_country.isin(EURO) & (v.est_value > 0) & (v.est_value < 1e9)]
    rows += [dict(insight="test calls caught by R1-R4 with no PIN in 2 years", value=len(calls)),
             dict(insight="  ...of which from euro-area buyers with an estimate (< EUR 1bn)", value=len(eur)),
             dict(insight="  ...their total estimated value, EUR bn", value=eur.est_value.sum() / 1e9),
             dict(insight="  ...median estimated value, EUR", value=eur.est_value.median())]
    # 2. single-bid re-tenders
    pairs = S[S.strict_hit & S.rule.str.startswith("R1")].drop_duplicates("strict_pub_no")[["source_pub_no", "strict_pub_no", "bids_min"]]
    con.register("pr", pairs)
    W = con.execute(f"""
      WITH n AS (SELECT pub_no, procedure_id, form_type::VARCHAR AS ft, winners, bids_min FROM read_parquet('{NOTICES}')),
      newproc AS (SELECT pr.*, n.procedure_id AS new_pid FROM pr JOIN n ON n.pub_no = pr.strict_pub_no),
      newaward AS (SELECT procedure_id AS new_pid, any_value(winners) AS new_winners, min(bids_min) AS new_bids
                   FROM n WHERE ft = 'result' AND procedure_id IS NOT NULL GROUP BY 1)
      SELECT newproc.*, a.winners AS old_winners, newaward.new_winners, newaward.new_bids
      FROM newproc JOIN newaward USING (new_pid) LEFT JOIN n a ON a.pub_no = newproc.source_pub_no""").df()
    W["incumbent_won_again"] = [bool(names(a) & names(b)) for a, b in zip(W.old_winners, W.new_winners)]
    W = W[W.new_bids.notna() & W.bids_min.notna()]
    for lab, m in (("old award had a single bid", W.bids_min == 1), ("old award had 2+ bids", W.bids_min >= 2)):
        x = W[m]
        rows += [dict(insight=f"re-tenders with a published award, {lab}", value=len(x)),
                 dict(insight="  ...median bids at the re-tender", value=x.new_bids.median()),
                 dict(insight="  ...share with a single bid again", value=(x.new_bids == 1).mean()),
                 dict(insight="  ...share where a previous winner won again", value=x.incumbent_won_again.mean())]
    # 3. clockwork buyers (track record over all alerts whose window closed by the data end)
    end = S.window_end.max()
    g = S[S.window_end <= end].groupby("buyer_key").agg(n=("strict_hit", "size"), rate=("strict_hit", "mean"),
                                                        name=("buyer_name", "first"), country=("buyer_country", "first"))
    clock = g[(g.n >= 10) & (g.rate >= 0.9)].sort_values("n", ascending=False)
    clock.to_csv(os.path.join(OUT, "clockwork_buyers.csv"))
    rows += [dict(insight="buyers with 10+ closed alerts", value=int((g.n >= 10).sum())),
             dict(insight="  ...of which re-tendered the same object on time >= 90%", value=len(clock))]
    # 4. declared-date field usage
    f = con.execute(f"""SELECT count(*) AS calls, count(*) FILTER (WHERE future_notice IS NOT NULL OR
                          (recurrence_desc IS NOT NULL AND length(recurrence_desc) > 2)) AS with_date
                        FROM read_parquet('{NOTICES}') WHERE form_type = 'competition'""").fetchone()
    rows += [dict(insight="call notices 2018-2026", value=f[0]),
             dict(insight="  ...that fill in when the next notice is expected", value=f[1]),
             dict(insight="  ...share", value=f[1] / f[0])]
    R = pd.DataFrame(rows)
    R.to_csv(os.path.join(OUT, "insights.csv"), index=False)
    pd.set_option("display.width", 200, "display.max_colwidth", 80)
    print(R.to_string(index=False))
    print(clock.head(15).to_string())


if __name__ == "__main__":
    main()
