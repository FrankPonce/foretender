"""Pick strong, checkable proof cases from data/out/scored.parquet.

A strong case is out of sample (test split), a *strict* hit (same buyer, same 5-digit CPV, similar title),
from a non-PIN rule, with no PIN or market consultation before the call, and with a low random-timing null
or on a rare buyer x class pair. Writes data/out/proof_cases.md and proof_cases.csv.
"""
import os
import sys

import pandas as pd
import pyarrow.parquet as pq

sys.path.insert(0, os.path.dirname(__file__))
from cases import url  # noqa: E402
from harness import NOTICES  # noqa: E402

OUT = os.path.join(os.path.dirname(__file__), "..", "data", "out")
PER_RULE = int(os.environ.get("PER_RULE", "5"))
MAX_NULL = float(os.environ.get("MAX_NULL", "0.35"))


def main():
    cols = [c for c in pq.read_schema(os.path.join(OUT, "scored.parquet")).names]
    S = pd.read_parquet(os.path.join(OUT, "scored.parquet"), columns=cols,
                        filters=[("split", "=", "test"), ("hit_strict", "=", True)])
    S = S[~S.rule.str.startswith("R0") & ~S.pin_before & ((S.null_rate <= MAX_NULL) | S.rare_pair)]
    print(f"{len(S):,} candidate strict, no-PIN, low-null test hits", flush=True)
    n = pd.read_parquet(NOTICES, columns=["pub_no", "title", "buyer_name", "buyer_country"])
    t = n.set_index("pub_no")
    S["strict_title"] = S.strict_pub_no.map(t.title)
    if "buyer_name" not in S:
        S["buyer_name"] = S.source_pub_no.map(t.buyer_name)
    if "buyer_country" not in S:
        S["buyer_country"] = S.source_pub_no.map(t.buyer_country)
    S["source_title"] = S.source_pub_no.map(t.title)
    S["strict_lead_days"] = (S.strict_date - S.signal_date).dt.days
    S = S.sort_values(["rare_pair", "null_rate", "strict_lead_days"], ascending=[False, True, False])
    out = []
    for rule, g in S.groupby("rule"):
        g = g.drop_duplicates("buyer_key").drop_duplicates("strict_pub_no")
        out.append(g.groupby("buyer_country", group_keys=False, observed=True).head(1).head(PER_RULE))
    C = pd.concat(out)
    keep = ["rule", "buyer_name", "buyer_country", "signal_date", "source_pub_no", "source_title", "evidence",
            "window_start", "window_end", "strict_date", "strict_pub_no", "strict_title", "strict_lead_days",
            "null_rate", "rare_pair", "past_calls_3y"]
    C[keep].to_csv(os.path.join(OUT, "proof_cases.csv"), index=False)
    L = ["# Proof cases (out of sample, strict hits, no PIN beforehand)", ""]
    for r in C.itertuples():
        L += [f"## {r.rule}: {r.buyer_name} ({r.buyer_country})",
              f"- Signal public {r.signal_date:%Y-%m-%d}: {r.evidence} [{r.source_pub_no}]({url(r.source_pub_no)})",
              f"  - signalling notice: \"{str(r.source_title)[:160]}\"",
              f"- Predicted window: {r.window_start:%Y-%m-%d} to {r.window_end:%Y-%m-%d}",
              f"- Call published {r.strict_date:%Y-%m-%d} ({r.strict_lead_days} days after the signal): "
              f"\"{str(r.strict_title)[:160]}\" [{r.strict_pub_no}]({url(r.strict_pub_no)})",
              f"- No PIN or market consultation before the call. Random-timing null {r.null_rate:.0%}; "
              f"buyer's calls in this class in the 3 years before: {r.past_calls_3y}", ""]
    open(os.path.join(OUT, "proof_cases.md"), "w", encoding="utf-8").write("\n".join(L))
    print(C.groupby("rule").size().to_string())


if __name__ == "__main__":
    main()
