"""R6 evaluation: merge the sharded LLM outputs, build dated predictions from verified quotes, score what can be scored.

Most Viran documents are from 2026, so most windows close after the data ends (2026-11-27): those are reported as
live alerts with their verbatim quote. Windows that have closed are scored with the same harness as every rule.
Outputs: data/out/doc_signals_all.jsonl, doc_predictions.parquet, r6_summary.csv, r6_examples.md
"""
import glob
import json
import os
import sys

import pandas as pd

sys.path.insert(0, os.path.dirname(__file__))
import doc_rules  # noqa: E402
from harness import Harness, load_notices  # noqa: E402

OUT = os.path.join(os.path.dirname(__file__), "..", "data", "out")


def main():
    rows = []
    for f in sorted(glob.glob(os.path.join(OUT, "doc_signals*.jsonl"))):
        if f.endswith("_all.jsonl"):
            continue
        rows += [json.loads(l) for l in open(f, encoding="utf-8") if l.strip()]
    allp = os.path.join(OUT, "doc_signals_all.jsonl")
    with open(allp, "w", encoding="utf-8") as fo:
        for r in rows:
            fo.write(json.dumps(r, ensure_ascii=False) + "\n")
    D = pd.DataFrame(rows)
    docs = D.document_id.nunique()
    ver = D[D.get("verified", False) == True]  # noqa: E712
    err = D["error"].notna().sum() if "error" in D else 0
    print(f"{docs:,} documents read; {len(ver):,} verified forward-looking quotes from "
          f"{ver.document_id.nunique():,} documents; {err:,} passage errors", flush=True)
    print(ver.type.value_counts().to_string(), flush=True)
    P = doc_rules.build(allp)
    P.to_parquet(os.path.join(OUT, "doc_predictions.parquet"), index=False)
    n = load_notices()
    h = Harness(n)
    end = n.pub_date.max()
    S = h.score(P[P.cpvs.map(len) > 0].reset_index(drop=True))
    S["closed"] = S.window_end <= end
    T = S.groupby("rule").agg(predictions=("hit", "size"), closed=("closed", "sum"))
    C = S[S.closed]
    T["closed_hits"] = C.groupby("rule").hit.sum()
    T["closed_precision"] = C.groupby("rule").hit.mean()
    T["closed_null"] = C.groupby("rule").null_rate.mean()
    T.loc["ALL"] = [len(S), int(S.closed.sum()), int(C.hit.sum()), C.hit.mean(), C.null_rate.mean()]
    T.to_csv(os.path.join(OUT, "r6_summary.csv"))
    print(T.round(3).to_string())
    L = ["# R6 examples: verified quotes from tender documents", "", "## Closed windows that hit", ""]
    for r in C[C.hit].head(12).itertuples():
        L += [f"- {r.buyer_name} ({r.buyer_country}): {r.evidence[:400]}  ",
              f"  window {r.window_start:%Y-%m-%d} to {r.window_end:%Y-%m-%d}; call {r.hit_date:%Y-%m-%d} \"{str(r.hit_title)[:120]}\" ({r.hit_pub_no})"]
    L += ["", "## Live (window still open)", ""]
    for r in S[~S.closed].sort_values("window_start").head(25).itertuples():
        L += [f"- {r.buyer_name} ({r.buyer_country}), window {r.window_start:%Y-%m-%d} to {r.window_end:%Y-%m-%d}: {r.evidence[:400]}"]
    open(os.path.join(OUT, "r6_examples.md"), "w", encoding="utf-8").write("\n".join(L))


if __name__ == "__main__":
    main()
