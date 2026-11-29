"""List test-period contract-clock alerts with an explicit end date and a contract period in the title that were
NOT followed by a same-object call (false alerts), plus what the buyer published instead. For the write-up's failure case."""
import os
import sys

import pandas as pd

sys.path.insert(0, os.path.dirname(__file__))
from rulelist import PERIOD  # noqa: E402

OUT = os.path.join(os.path.dirname(__file__), "..", "data", "out")
P = pd.read_parquet(os.path.join(OUT, "strict_scored.parquet"))
P = P[(P.split == "test") & P.rule.str.startswith("R1") & P.evidence.str.contains("BT-537", regex=False)
      & P.title.fillna("").str.contains(PERIOD)]
print(f"{len(P):,} explicit-end, period-in-title R1 alerts on test; strict precision {P.strict_hit.mean():.3f}, "
      f"class-level precision {P.class_hit.mean():.3f}")
F = P[~P.strict_hit].sort_values("window_end", ascending=False).drop_duplicates("buyer_key")
pd.set_option("display.width", 250, "display.max_colwidth", 110)
print(F[["buyer_name", "buyer_country", "source_pub_no", "title", "contract_end", "window_start", "window_end", "class_hit"]].head(25).to_string(index=False))
F.head(200).to_csv(os.path.join(OUT, "failure_candidates.csv"), index=False)
