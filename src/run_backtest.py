"""End-to-end backtest: rules -> predictions -> scored -> summary tables + dated case file.

Splits (no peeking):
  calibration : predictions whose whole window ends on/before CAL_END   (tune windows here)
  test        : predictions whose window starts after CAL_END (frozen rule parameters), fully observed
The cascade miner only sees data up to CAL_END and fires on antecedents after it.
"""
from __future__ import annotations

import os
import sys

import pandas as pd

sys.path.insert(0, os.path.dirname(__file__))
from harness import Harness, load_notices, summarise  # noqa: E402
import rules as R  # noqa: E402
import cascade  # noqa: E402

ROOT = os.path.join(os.path.dirname(__file__), "..")
OUT = os.path.join(ROOT, "data", "out")
CAL_END = pd.Timestamp(os.environ.get("CAL_END", "2025-05-31"))


def cpv_labels():
    p = os.path.join(ROOT, "data", "ref", "cpv_labels.csv")
    if not os.path.exists(p):
        return {}
    df = pd.read_csv(p, dtype=str)
    lab = dict(zip(df.code8, df.EN))
    out = {}
    for k in (2, 3, 4, 5):
        for code, en in lab.items():
            pre = code[:k]
            if code == pre.ljust(8, "0"):
                out[pre] = en
    out.update(lab)
    return out


def main():
    os.makedirs(OUT, exist_ok=True)
    n = load_notices()
    print(f"notices {len(n):,}  {n.pub_date.min():%Y-%m-%d} .. {n.pub_date.max():%Y-%m-%d}", flush=True)
    h = Harness(n)
    labels = cpv_labels()

    preds = []
    cache = os.path.join(OUT, "cache")
    os.makedirs(cache, exist_ok=True)
    for rule in R.ALL_RULES:
        cp = os.path.join(cache, f"{rule.__name__}.parquet")
        if os.path.exists(cp) and os.environ.get("NO_CACHE") != "1":
            p = pd.read_parquet(cp)
            p["cpvs"] = p.cpvs.apply(list)
        else:
            p = rule(n)
            p.to_parquet(cp, index=False)
        print(f"{rule.__name__}: {len(p):,} predictions", flush=True)
        preds.append(p)
    if os.environ.get("SKIP_CASCADE") != "1":
        mined = cascade.mine(n, CAL_END)
        mined["label_a"] = mined.ca.map(labels)
        mined["label_b"] = mined.cb.map(labels)
        mined.to_csv(os.path.join(OUT, "cascade_rulebook.csv"), index=False)
        print(f"cascade: {len(mined)} rules mined on data <= {CAL_END:%Y-%m-%d}", flush=True)
        preds.append(cascade.apply_rules(n, mined, CAL_END, labels))
    docp = os.path.join(OUT, "doc_predictions.parquet")
    if os.path.exists(docp):
        d = pd.read_parquet(docp)
        d["cpvs"] = d.cpvs.apply(list)
        print(f"doc rules (R6): {len(d):,} predictions", flush=True)
        preds.append(d)
    P = pd.concat(preds, ignore_index=True)

    S = h.score(P)
    # split on the time the prediction is ABOUT: windows tuned on the past, judged on the future
    S["split"] = "straddle"
    S.loc[S.window_end <= CAL_END, "split"] = "calibration"
    S.loc[S.window_start > CAL_END, "split"] = "test"
    S.to_parquet(os.path.join(OUT, "scored.parquet"), index=False)

    for split in ("calibration", "test"):
        t = summarise(S[S.split == split])
        t.to_csv(os.path.join(OUT, f"summary_{split}.csv"))
        print(f"\n== {split} ==\n{t.round(3).to_string()}", flush=True)

    import scorecard
    U = scorecard.build_units(S, h.comp)
    card, tiers, curve, U = scorecard.fit_and_report(U, CAL_END, target=0.95, out_dir=OUT)
    print(f"\n== scorecard points ==\n{card.to_string(index=False)}\n\n== tiers ==\n{tiers.round(3).to_string(index=False)}"
          f"\n\n== test calibration curve ==\n{curve.round(3).to_string()}", flush=True)

    from cases import pick_cases, write_markdown
    C = pick_cases(S, per_rule=8, split="test")
    write_markdown(C, os.path.join(OUT, "cases_test.md"), "Out-of-sample dated cases")
    print(f"wrote {len(C)} cases", flush=True)


if __name__ == "__main__":
    main()
