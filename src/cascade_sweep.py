"""Sweep the R5 cascade miner's thresholds with an earlier mining cutoff, so its windows close inside the data.

Mining sees data up to MINE_END only; rules fire on antecedents after MINE_END. Every prediction is out of
sample with respect to mining. Writes data/out/cascade_sweep.csv and the rulebook + scored predictions of the
setting chosen by `--pick` (default: the one with the highest lift and at least 200 observable predictions).
Usage: uv run python src/cascade_sweep.py [MINE_END]
"""
import itertools
import os
import sys

import pandas as pd

sys.path.insert(0, os.path.dirname(__file__))
import cascade  # noqa: E402
from harness import Harness, load_notices  # noqa: E402
from run_backtest import OUT, cpv_labels  # noqa: E402

MINE_END = pd.Timestamp(sys.argv[1] if len(sys.argv) > 1 else "2023-06-30")
GRID = list(itertools.product([8, 15, 30], [1.5, 2.0, 3.0], [0.03, 0.05, 0.10]))


def main():
    n = load_notices()
    h = Harness(n)
    labels = cpv_labels()
    rows, best = [], None
    for mb, ml, mc in GRID:
        cascade.MIN_BUYERS, cascade.MIN_LIFT, cascade.MIN_CONF = mb, ml, mc
        mined = cascade.mine(n, MINE_END)
        if mined.empty:
            rows.append(dict(min_buyers=mb, min_lift=ml, min_conf=mc, rules=0))
            continue
        p = cascade.apply_rules(n, mined, MINE_END, labels)
        s = h.score(p)
        s = s[s.observable]
        r = dict(min_buyers=mb, min_lift=ml, min_conf=mc, rules=len(mined), predictions=len(s),
                 precision=s.hit.mean(), null=s.null_rate.mean(), strict_precision=s.hit_strict.mean(),
                 rare_predictions=int(s.rare_pair.sum()), rare_precision=s[s.rare_pair].hit.mean(),
                 rare_null=s[s.rare_pair].null_rate.mean(), share_hits_without_pin=(s.hit & ~s.pin_before).sum() / max(s.hit.sum(), 1))
        r["lift"] = r["precision"] / r["null"] if r["null"] else float("nan")
        r["rare_lift"] = r["rare_precision"] / r["rare_null"] if r["rare_null"] else float("nan")
        rows.append(r)
        print(r, flush=True)
        if len(s) >= 200 and (best is None or r["lift"] > best[0]["lift"]):
            mined["label_a"], mined["label_b"] = mined.ca.map(labels), mined.cb.map(labels)
            best = (r, mined, s)
    out = pd.DataFrame(rows)
    out.to_csv(os.path.join(OUT, "cascade_sweep.csv"), index=False)
    print(out.round(3).to_string(index=False))
    if best:
        r, mined, s = best
        print("picked", r)
        mined.to_csv(os.path.join(OUT, "cascade_rulebook.csv"), index=False)
        s.to_parquet(os.path.join(OUT, "cascade_scored.parquet"), index=False)


if __name__ == "__main__":
    main()
