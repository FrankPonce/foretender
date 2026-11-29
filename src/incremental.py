"""Incremental value over the PIN baseline on test: distinct same-object calls caught by each rule family, how many the PIN
rule also caught, and how many had no PIN or market consultation at all. Writes data/out/incremental.csv."""
import os
import pandas as pd
OUT = os.path.join(os.path.dirname(__file__), "..", "data", "out")
P = pd.read_parquet(os.path.join(OUT, "strict_scored.parquet"),
                    columns=["split", "rule", "strict_hit", "strict_pub_no", "no_prior_pin", "warning_days"])
P = P[(P.split == "test") & P.strict_hit]
pin = set(P[P.rule.str.startswith("R0")].strict_pub_no)
rows = []
fams = {"R1 contract clock": "R1", "R2 declared recurrence": "R2", "R3 failed procedure": "R3", "R4 modification": "R4"}
allc = set()
for name, pre in list(fams.items()) + [("R1 + R2 + R3 + R4", "R")]:
    x = P[P.rule.str.startswith(pre) & ~P.rule.str.startswith("R0")]
    calls = set(x.strict_pub_no)
    nopin = set(x[x.no_prior_pin].strict_pub_no)
    rows.append(dict(rules=name, distinct_calls=len(calls), also_caught_by_pin=len(calls & pin),
                     not_caught_by_pin=len(calls - pin), no_pin_at_all=len(nopin),
                     median_warning_days=x.warning_days.median()))
rows.append(dict(rules="R0 PIN baseline", distinct_calls=len(pin), also_caught_by_pin=len(pin), not_caught_by_pin=0, no_pin_at_all=0,
                 median_warning_days=P[P.rule.str.startswith("R0")].warning_days.median()))
T = pd.DataFrame(rows)
T.to_csv(os.path.join(OUT, "incremental.csv"), index=False)
print(T.to_string(index=False))
