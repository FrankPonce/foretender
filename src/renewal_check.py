"""Does a stated renewal option explain contract-clock false alerts? Strict precision of R1 by renewal statement."""
import os
import pandas as pd
OUT = os.path.join(os.path.dirname(__file__), "..", "data", "out")
P = pd.read_parquet(os.path.join(OUT, "strict_scored.parquet"), columns=["split", "rule", "evidence", "strict_hit", "class_hit", "placebo_rate"])
P = P[P.rule.str.startswith("R1")]
P["renewal_stated"] = P.evidence.str.contains("renewal", case=False)
P["end_explicit"] = P.evidence.str.contains("BT-537", regex=False)
T = P.groupby(["split", "renewal_stated", "end_explicit"]).agg(n=("strict_hit", "size"), strict_precision=("strict_hit", "mean"),
                                                               class_precision=("class_hit", "mean"), placebo=("placebo_rate", "mean"))
T["placebo_lift"] = T.strict_precision / T.placebo
T.to_csv(os.path.join(OUT, "renewal_check.csv"))
print(T.round(3).to_string())
