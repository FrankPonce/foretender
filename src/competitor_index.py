"""Competitor view: "your competitor's contracts are about to reopen".

For every live alert (data/out/live_alerts.csv: window open or opening by mid-2027, no same-object call seen yet)
find who won the contract last time (the award notice behind the alert, or for declared-date alerts the award in
the same procedure). Group by winning supplier -> site/data/competitors.json.

Only legal entities are kept (the name must carry a company legal form), so no natural persons are published.
Exact winner-name matching (case/space-normalised); no fuzzy entity resolution.
"""
import json
import re
from pathlib import Path

import duckdb

OUT = Path("site/data/competitors.json")
LEGAL = re.compile(
    r"\b(gmbh|ag|a/s|aps|as|asa|ab|oy|oyj|sa|s\.a\.?|sas|sarl|s\.?r\.?l\.?|s\.?l\.?u?|spa|s\.p\.a\.?|ltd|limited|plc|llp|inc|bv|b\.v\.?|nv|n\.v\.?|"
    r"kg|ohg|se|sp\. ?z ?o\.? ?o\.?|s\.?r\.?o\.?|a\.?s\.?|d\.?o\.?o\.?|kft|zrt|nyrt|bt|oü|uab|sia|ead|eood|ad|d\.?d\.?|"
    r"lda|unipessoal|ae|aps|i/s|k/s|e\.?v\.?|gbr|ug|co\.|corp|group|consortium|ute)\b", re.I)
RULE_WHY = {
    "R2_declared_recurrence": "The buyer wrote its next-notice date into the last notice.",
    "R1b_expiry_single_bid": "The contract ends soon and last time only one company bid.",
    "R1c_expiry_no_competition": "The contract ends soon and was last awarded without competition.",
    "R1a_contract_expiry": "The contract's stated end date is near.",
}


def norm(s):
    return re.sub(r"\s+", " ", str(s)).strip().lower()


def main():
    con = duckdb.connect()
    con.execute("SET memory_limit='6GB'")
    con.execute("CREATE TABLE a AS SELECT * FROM read_csv_auto('data/out/live_alerts.csv')")
    con.execute("""CREATE TABLE aw AS SELECT pub_no, procedure_id, pub_date, winners, bids_max FROM 'data/ted/notices.parquet'
                   WHERE winners IS NOT NULL AND len(winners) > 0
                     AND procedure_id IN (SELECT source_procedure_id FROM a)""")
    df = con.execute("""
        WITH j AS (
          SELECT a.*, coalesce(d.winners, p.winners) AS winners, coalesce(d.bids_max, p.bids_max) AS bids,
                 coalesce(d.pub_no, p.pub_no) AS award_no, coalesce(d.pub_date, p.pub_date) AS award_date,
                 row_number() OVER (PARTITION BY a.pred_id ORDER BY p.pub_date DESC NULLS LAST) AS rn
          FROM a LEFT JOIN aw d ON d.pub_no = a.source_pub_no
                 LEFT JOIN aw p ON p.procedure_id = a.source_procedure_id)
        SELECT * EXCLUDE rn FROM j WHERE rn = 1 AND winners IS NOT NULL""").df()
    rows = df.explode("winners").dropna(subset=["winners"])
    rows = rows[rows.winners.map(lambda w: bool(LEGAL.search(str(w))))]
    rows["key"] = rows.winners.map(norm)
    names = rows.groupby("key").winners.agg(lambda s: s.value_counts().index[0])
    sup = {}
    for k, g in rows.groupby("key"):
        g = g.sort_values(["window_start", "value"], ascending=[True, False]).drop_duplicates(["buyer_key", "title"])
        opps = []
        for r in g.itertuples():
            v = r.value if r.value == r.value else None
            opps.append({
                "b": r.buyer_name, "c": r.buyer_country, "t": str(r.title)[:140],
                "ws": str(r.window_start)[:10], "we": str(r.window_end)[:10],
                "rule": r.rule, "why": RULE_WHY.get(r.rule, ""),
                "bids": None if r.bids != r.bids else int(r.bids),
                "v": None if v is None else round(float(v)),
                "src": r.source_pub_no, "aw": r.award_no,
                "end": None if r.contract_end != r.contract_end or r.contract_end is None else str(r.contract_end)[:10],
            })
        sup[k] = {"n": names[k], "o": opps}
    # keep suppliers with at least 2 open opportunities (an incumbent with a book of business)
    sup = {k: v for k, v in sup.items() if len(v["o"]) >= 2}
    ranked = sorted(sup.values(), key=lambda s: -len(s["o"]))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps({"data_end": "2026-11-27", "suppliers": ranked}, ensure_ascii=False, separators=(",", ":")), encoding="utf8")
    print(f"{len(df):,} alerts with a known last winner; {len(ranked):,} suppliers with >=2 open opportunities; "
          f"{sum(len(s['o']) for s in ranked):,} opportunities; {OUT.stat().st_size/1e6:.1f} MB")
    for s in ranked[:15]:
        print(len(s["o"]), s["n"])


if __name__ == "__main__":
    main()
