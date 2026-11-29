"""The tuning dial: false positives vs false negatives, on the test period.

Denominator for false negatives: test re-tenders, i.e. calls published 2025-06-01..2026-11-27 for which the same buyer had
published a strictly similar call (same 5-digit CPV, similar title) in the 8 years before. A re-tender counts as caught by a
setting if some alert of that setting had it as its strict hit (published inside the window, after the alert date).
Settings, from most sensitive to most precise:
  all rules R0-R4 | R1-R4 (no PIN) | contract end dates only | contract end, no renewals left |
  90% rule list | 95% rule list
Output: data/out/dial.csv
"""
import os
import sys

import duckdb
import pandas as pd

sys.path.insert(0, os.path.dirname(__file__))
from harness import NOTICES  # noqa: E402
from strict_eval import STOP  # noqa: E402

OUT = os.path.join(os.path.dirname(__file__), "..", "data", "out")
T0, T1 = "2025-06-01", "2026-11-27"


def main():
    con = duckdb.connect()
    con.execute("SET memory_limit='150GB'; SET threads=32")
    con.execute(f"""CREATE TABLE c AS SELECT DISTINCT pub_no, buyer_key, pub_date, procedure_id, title, substr(cpv, 1, 5) AS cpv5
                    FROM (SELECT pub_no, buyer_key, pub_date, procedure_id, title, unnest(cpvs) AS cpv
                          FROM read_parquet('{NOTICES}') WHERE form_type = 'competition' AND buyer_key IS NOT NULL)
                    WHERE length(cpv) >= 5""")
    re_t = con.execute(f"""
      WITH t AS (SELECT * FROM c WHERE pub_date BETWEEN DATE '{T0}' AND DATE '{T1}'),
      j AS (SELECT t.pub_no,
              list_distinct(list_filter(regexp_split_to_array(lower(t.title), '[^[:alnum:]]+'), lambda x: length(x) >= 4 AND NOT list_contains({STOP}, x))) AS a,
              list_distinct(list_filter(regexp_split_to_array(lower(p.title), '[^[:alnum:]]+'), lambda x: length(x) >= 4 AND NOT list_contains({STOP}, x))) AS b
            FROM t JOIN c p ON p.buyer_key = t.buyer_key AND p.cpv5 = t.cpv5 AND p.pub_date < t.pub_date
             AND p.pub_date >= t.pub_date - INTERVAL 8 YEAR
             AND (t.procedure_id IS NULL OR p.procedure_id IS NULL OR p.procedure_id <> t.procedure_id))
      SELECT DISTINCT pub_no FROM j WHERE len(a) > 0 AND len(b) > 0
        AND len(list_intersect(a, b)) * 1.0 / len(list_distinct(list_concat(a, b))) >= 0.25""").df()
    all_calls = con.execute(f"SELECT count(DISTINCT pub_no) FROM c WHERE pub_date BETWEEN DATE '{T0}' AND DATE '{T1}'").fetchone()[0]
    R = set(re_t.pub_no)
    print(f"test calls {all_calls:,}; of which re-tenders of an earlier same-object call {len(R):,}", flush=True)
    S = pd.read_parquet(os.path.join(OUT, "strict_scored.parquet"),
                        columns=["pred_id", "split", "rule", "evidence", "strict_hit", "strict_pub_no", "warning_days"])
    S = S[S.split == "test"]
    tiers = {}
    for tag in ("strict90", "strict95"):
        p = os.path.join(OUT, f"rulelist_tier_test_{tag}.parquet")
        if os.path.exists(p):
            tiers[tag] = set(pd.read_parquet(p, columns=["pred_id"]).pred_id)
    ren = S.evidence.str.contains("renewal", case=False)
    settings = [
        ("1. every rule incl. PIN (R0-R4)", S.rule.str.match(r"R[0-4]")),
        ("2. rules R1-R4, no PIN", S.rule.str.match(r"R[1-4]")),
        ("3. contract end dates only (R1)", S.rule.str.startswith("R1")),
        ("4. contract end, no renewal stated (R1)", S.rule.str.startswith("R1") & ~ren),
        ("5. 90% rule list", S.pred_id.isin(tiers.get("strict90", set()))),
        ("6. 95% rule list", S.pred_id.isin(tiers.get("strict95", set()))),
    ]
    rows = []
    for name, m in settings:
        x = S[m]
        caught = set(x[x.strict_hit].strict_pub_no) & R
        rows.append(dict(setting=name, alerts=len(x), precision=x.strict_hit.mean(), false_alerts=int((~x.strict_hit).sum()),
                         retenders_caught=len(caught), share_of_retenders_caught=len(caught) / len(R),
                         median_warning_days=x.loc[x.strict_hit, "warning_days"].median()))
    D = pd.DataFrame(rows)
    D.to_csv(os.path.join(OUT, "dial.csv"), index=False)
    pd.set_option("display.width", 200)
    print(D.round(3).to_string(index=False))


if __name__ == "__main__":
    main()
