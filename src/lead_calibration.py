"""How long before a contract ends does the buyer publish the re-tender?

For every award with a known contract end (rules.contract_ends), look for the same buyer's call in
the same CPV class within [end - 24 months, end + 6 months] and keep the call closest to the end.
offset_days = call date - contract end (negative = published before the old contract expires).

Only contracts ending on/before CAL_END are used, so the window we freeze for R1 never saw the
test period. Writes data/out/lead_calibration.csv and prints quantiles by segment.
"""
import os
import sys

import duckdb
import pandas as pd

sys.path.insert(0, os.path.dirname(__file__))
from harness import load_notices, cpv_prefixes  # noqa: E402
from rules import contract_ends  # noqa: E402

ROOT = os.path.join(os.path.dirname(__file__), "..")
CAL_END = pd.Timestamp(os.environ.get("CAL_END", "2025-05-31"))


def offsets(n: pd.DataFrame, k=4, before_m=24, after_m=6) -> pd.DataFrame:
    aw = contract_ends(n)
    aw = aw[(aw.contract_end <= CAL_END) & (aw.contract_end >= n.pub_date.min() + pd.DateOffset(months=before_m))]
    a = aw[["pub_no", "buyer_key", "contract_end", "procedure_id", "cpvs", "framework", "bids_min",
            "buyer_country", "duration_m_max", "cpv_main"]].copy()
    a["cpvk"] = a.cpvs.apply(lambda c: cpv_prefixes(c, k))
    a = a.explode("cpvk").dropna(subset=["cpvk"]).drop(columns="cpvs")
    c = n[n.form_type == "competition"][["pub_no", "buyer_key", "pub_date", "procedure_id", "cpvs"]].copy()
    c["cpvk"] = c.cpvs.apply(lambda x: cpv_prefixes(x, k))
    c = c.explode("cpvk").dropna(subset=["cpvk"]).drop(columns="cpvs")
    con = duckdb.connect()
    con.register("a", a)
    con.register("c", c)
    r = con.execute(f"""
        SELECT a.pub_no, any_value(a.buyer_key) buyer_key, any_value(a.contract_end) contract_end,
               any_value(a.framework) framework, any_value(a.bids_min) bids_min,
               any_value(a.buyer_country) country, any_value(a.cpv_main) cpv_main,
               arg_min(c.pub_no, abs(datediff('day', a.contract_end, c.pub_date))) AS call_pub_no,
               arg_min(datediff('day', a.contract_end, c.pub_date), abs(datediff('day', a.contract_end, c.pub_date))) AS offset_days
        FROM a LEFT JOIN c ON a.buyer_key = c.buyer_key AND a.cpvk = c.cpvk
          AND c.pub_date BETWEEN a.contract_end - INTERVAL {before_m} MONTH AND a.contract_end + INTERVAL {after_m} MONTH
          AND (a.procedure_id IS NULL OR c.procedure_id IS NULL OR a.procedure_id <> c.procedure_id)
        GROUP BY a.pub_no
    """).df()
    return r


def main():
    n = load_notices()
    r = offsets(n)
    os.makedirs(os.path.join(ROOT, "data", "out"), exist_ok=True)
    r.to_csv(os.path.join(ROOT, "data", "out", "lead_calibration.csv"), index=False)
    found = r.offset_days.notna()
    print(f"contracts ending <= {CAL_END:%Y-%m-%d}: {len(r):,}; re-tender found in [-24m,+6m]: {found.mean():.1%}")
    q = [0.1, 0.25, 0.5, 0.75, 0.9]
    print("offset quantiles (days, call - end):", r.offset_days.quantile(q).round().to_dict())
    r["div"] = r.cpv_main.str[:2]
    r["seg_fw"] = r.framework.map({True: "framework", False: "contract"})
    for seg in ("seg_fw", "div", "country"):
        g = r[found].groupby(seg).offset_days
        t = pd.DataFrame({"n": g.size(), "p25": g.quantile(.25), "median": g.median(), "p75": g.quantile(.75),
                          "found_rate": r.groupby(seg).offset_days.apply(lambda s: s.notna().mean())})
        print(f"\nby {seg}\n{t[t.n >= 50].sort_values('n', ascending=False).head(15).round(0).to_string()}")


if __name__ == "__main__":
    main()
