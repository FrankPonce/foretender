"""Cross-check the two independent extraction paths (TED search API vs bulk XML) on overlapping notices.

If our XML parser and TED's own API agree field-by-field, the derived facts (contract end, bids,
winners) are trustworthy. Writes data/out/source_agreement.csv.
"""
import glob
import gzip
import json
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(__file__))
from build_tables import parse  # noqa: E402

ROOT = os.path.join(os.path.dirname(__file__), "..")


def main():
    rows = []
    for f in sorted(glob.glob(os.path.join(ROOT, "data", "ted", "raw", "*.jsonl.gz"))):
        with gzip.open(f, "rt", encoding="utf-8") as fh:
            rows += [parse(json.loads(l)) for l in fh]
    api = pd.DataFrame(rows).drop_duplicates("pub_no").set_index("pub_no")
    xml = pd.read_parquet(os.path.join(ROOT, "data", "ted", "notices.parquet"), filters=[("pub_no", "in", list(api.index))]).set_index("pub_no")
    common = api.index.intersection(xml.index)
    print(f"API notices {len(api):,}, XML notices {len(xml):,}, overlap {len(common):,}")
    a, x = api.loc[common], xml.loc[common]
    out = []

    def cmp(name, fa, fx, tol=None):
        va, vx = fa(a), fx(x)
        both = va.notna() & vx.notna()
        if tol is None:
            eq = (va[both].astype(str) == vx[both].astype(str))
        else:
            eq = (np.abs(va[both].astype(float) - vx[both].astype(float)) <= tol)
        out.append({"field": name, "api_present": va.notna().mean(), "xml_present": vx.notna().mean(),
                    "both": int(both.sum()), "agree": eq.mean() if both.any() else np.nan})

    cmp("form_type", lambda d: d.form_type, lambda d: d.form_type)
    cmp("buyer_key", lambda d: d.buyer_key, lambda d: d.buyer_key)
    cmp("cpv_main", lambda d: d.cpv_main, lambda d: d.cpv_main)
    cmp("procedure_id", lambda d: d.procedure_id, lambda d: d.procedure_id)
    cmp("pub_date", lambda d: pd.to_datetime(d.pub_date).dt.date, lambda d: pd.to_datetime(d.pub_date).dt.date)
    cmp("duration_m_max", lambda d: d.duration_m_max, lambda d: d.duration_m_max, tol=0.05)
    cmp("end_max", lambda d: pd.to_datetime(d.end_max).dt.date, lambda d: pd.to_datetime(d.end_max).dt.date)
    cmp("max_renewals", lambda d: d.max_renewals, lambda d: d.max_renewals, tol=0)
    cmp("bids_min", lambda d: d.bids_min, lambda d: d.bids_min, tol=0)
    cmp("n_lot_closed_nw", lambda d: d.n_lot_closed_nw, lambda d: d.n_lot_closed_nw, tol=0)
    cmp("n_winners", lambda d: d.winners.map(len).replace(0, np.nan), lambda d: d.winners.map(len).replace(0, np.nan), tol=0)
    cmp("future_notice", lambda d: pd.to_datetime(d.future_notice).dt.date, lambda d: pd.to_datetime(d.future_notice).dt.date)
    cmp("recurrent", lambda d: d.recurrent, lambda d: d.recurrent)
    cmp("framework", lambda d: d.framework, lambda d: d.framework)
    r = pd.DataFrame(out)
    os.makedirs(os.path.join(ROOT, "data", "out"), exist_ok=True)
    r.to_csv(os.path.join(ROOT, "data", "out", "source_agreement.csv"), index=False)
    print(r.round(3).to_string(index=False))


if __name__ == "__main__":
    main()
