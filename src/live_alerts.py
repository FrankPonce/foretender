"""Live alerts: what the frozen rules flag today (data end 2026-11-27) for windows that are still open.

Kept: R2 (buyer-declared next notice) and R1 contract-clock alerts with an explicit end date (BT-537) and no renewal
option stated, whose window is open or opens by mid-2027, and for which no same-object call has appeared yet
(same buyer, same 5-digit CPV, similar title, after the signal). Ranked by stated value. Writes data/out/live_alerts.csv
and live_alerts.md, so anyone can check them against TED later.
"""
import os
import sys

import duckdb
import pandas as pd

sys.path.insert(0, os.path.dirname(__file__))
from cases import url  # noqa: E402
from harness import NOTICES  # noqa: E402
from strict_eval import STOP  # noqa: E402

OUT = os.path.join(os.path.dirname(__file__), "..", "data", "out")
HORIZON = pd.Timestamp(os.environ.get("HORIZON", "2027-06-30"))


def main():
    con = duckdb.connect()
    con.execute(f"SET memory_limit='{os.environ.get('DUCK_MEM', '150GB')}'; SET threads=32")
    data_end = con.execute(f"SELECT max(pub_date) FROM read_parquet('{NOTICES}')").fetchone()[0]
    con.execute(f"""CREATE TABLE p AS SELECT pred_id, rule, buyer_key, buyer_name, buyer_country, signal_date, window_start,
                      window_end, source_pub_no, source_procedure_id, title, cpvs, evidence, est_value, total_value, contract_end
                    FROM read_parquet('{os.path.join(OUT, "scored.parquet")}')
                    WHERE window_end > TIMESTAMP '{data_end}' AND window_start <= TIMESTAMP '{HORIZON:%Y-%m-%d}' AND title IS NOT NULL
                      AND (rule = 'R2_declared_recurrence'
                           OR (rule LIKE 'R1%' AND evidence LIKE '%BT-537%' AND evidence NOT ILIKE '%renewal%'))""")
    con.execute(f"""CREATE TABLE c AS SELECT DISTINCT pub_no, buyer_key, pub_date, procedure_id, title, substr(cpv, 1, 5) AS cpv5
                    FROM (SELECT pub_no, buyer_key, pub_date, procedure_id, title, unnest(cpvs) AS cpv
                          FROM read_parquet('{NOTICES}') WHERE form_type = 'competition' AND buyer_key IS NOT NULL)
                    WHERE length(cpv) >= 5""")
    done = con.execute(f"""
      WITH pc AS (SELECT DISTINCT pred_id, buyer_key, signal_date, source_procedure_id, title, substr(cpv, 1, 5) AS cpv5
                  FROM (SELECT *, unnest(cpvs) AS cpv FROM p) WHERE length(cpv) >= 5),
      j AS (SELECT pc.pred_id,
              list_distinct(list_filter(regexp_split_to_array(lower(pc.title), '[^[:alnum:]]+'), lambda x: length(x) >= 4 AND NOT list_contains({STOP}, x))) AS a,
              list_distinct(list_filter(regexp_split_to_array(lower(c.title), '[^[:alnum:]]+'), lambda x: length(x) >= 4 AND NOT list_contains({STOP}, x))) AS b
            FROM pc JOIN c ON pc.buyer_key = c.buyer_key AND pc.cpv5 = c.cpv5 AND c.pub_date > pc.signal_date
             AND (pc.source_procedure_id IS NULL OR c.procedure_id IS NULL OR c.procedure_id <> pc.source_procedure_id))
      SELECT DISTINCT pred_id FROM j WHERE len(a) > 0 AND len(b) > 0
        AND len(list_intersect(a, b)) * 1.0 / len(list_distinct(list_concat(a, b))) >= 0.25""").df()
    P = con.execute("SELECT * EXCLUDE (cpvs) FROM p").df()
    P = P[~P.pred_id.isin(done.pred_id)].copy()
    P["value"] = P[["total_value", "est_value"]].max(axis=1)
    # typed-in placeholders (999 bids, 10^12 values) are treated as missing, not as huge contracts
    P.loc[(P.value >= 5e8) | (P.value < 1e3), "value"] = float("nan")
    P = P[~P.evidence.str.contains(r"9{3,} bid", regex=True)]
    P = P.sort_values(["window_start", "value"], ascending=[True, False]).drop_duplicates(["buyer_key", "title"])
    P.to_csv(os.path.join(OUT, "live_alerts.csv"), index=False)
    print(f"{len(P):,} live alerts (window open or opening by {HORIZON:%Y-%m-%d}); by rule:\n{P.rule.value_counts().to_string()}")
    L = [f"# Live alerts as of {pd.Timestamp(data_end):%Y-%m-%d} (no matching call published yet)", ""]
    for r in P.head(60).itertuples():
        v = f"{r.value:,.0f}" if pd.notna(r.value) else "n/a"
        L += [f"- **{r.buyer_name}** ({r.buyer_country}): \"{str(r.title)[:120]}\". Window {r.window_start:%Y-%m-%d} to "
              f"{r.window_end:%Y-%m-%d}. Evidence: {r.evidence[:200]} [{r.source_pub_no}]({url(r.source_pub_no)}). Stated value {v}"]
    open(os.path.join(OUT, "live_alerts.md"), "w", encoding="utf-8").write("\n".join(L))


if __name__ == "__main__":
    main()
