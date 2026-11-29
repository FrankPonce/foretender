"""R6: verified forward-looking quotes from tender documents -> dated predictions.

Signal date = publication of the notice the document belongs to (the document was public from then).
Buyer = the TED buyer_key of that notice when it is on TED, else country + normalised national id/name.
Window by statement type (explicit, editable):
  expected date given        -> [expected - 6 m, expected + 6 m]  (year only: Jul Y-1 .. Dec Y)
  separate_future_procurement-> [signal, signal + 18 m]
  later_phase                -> [signal + 3 m, signal + 30 m]
  contract_expiry / framework_end / option_or_extension (no date) -> [signal, signal + 24 m]
  planned_investment / other -> [signal, signal + 24 m]
"""
from __future__ import annotations

import json
import os
import re
import sys

import duckdb
import pandas as pd

sys.path.insert(0, os.path.dirname(__file__))
from build_tables import norm_id, norm_name  # noqa: E402
from harness import PRED_COLS  # noqa: E402
from ted_r2 import iso3  # noqa: E402

ROOT = os.path.join(os.path.dirname(__file__), "..")
M = lambda k: pd.DateOffset(months=k)  # noqa: E731
DEFAULT = {"separate_future_procurement": (0, 18), "later_phase": (3, 30), "contract_expiry": (0, 24),
           "framework_end": (0, 24), "option_or_extension": (0, 24), "planned_investment": (0, 24), "other": (0, 24)}


def window(t, expected, sig):
    if isinstance(expected, str):
        m = re.match(r"^(20\d\d)(?:-(\d\d))?$", expected.strip())
        if m:
            y = int(m.group(1))
            if m.group(2):
                c = pd.Timestamp(y, int(m.group(2)), 15)
                return max(sig, c - M(6)), c + M(6)
            return max(sig, pd.Timestamp(y - 1, 7, 1)), pd.Timestamp(y, 12, 31)
    a, b = DEFAULT.get(t, (0, 24))
    return sig + M(a), sig + M(b)


def build(path=os.path.join(ROOT, "data", "out", "doc_signals.jsonl")) -> pd.DataFrame:
    sig = pd.DataFrame([json.loads(l) for l in open(path, encoding="utf-8")])
    sig = sig[sig.get("verified", False) == True]  # noqa: E712
    con = duckdb.connect()
    hf = con.execute("""SELECT notice_ref, tender_id::VARCHAR AS tender_id, published_at, country, buyer_name, buyer_id,
                               title, cpv_codes FROM 'data/hf/data/notices.parquet'""").df()
    hf["pub_date"] = pd.to_datetime(hf.published_at, utc=True).dt.tz_localize(None).dt.normalize()
    ted = pd.read_parquet(os.path.join(ROOT, "data", "ted", "notices.parquet"), columns=["pub_no", "buyer_key"])
    tedmap = dict(zip(ted.pub_no, ted.buyer_key))

    def key(r):
        m = re.match(r"^ted:\w+:(\d+-\d{4})$", str(r.notice_ref))
        if m and m.group(1) in tedmap:
            return tedmap[m.group(1)]
        c = iso3(r.country)
        i = norm_id(r.buyer_id)
        return f"{c}|id:{i}" if i else f"{c}|nm:{norm_name(r.buyer_name)}"

    hf["buyer_key"] = hf.apply(key, axis=1)
    # the document's own notice, else the earliest notice of its tender
    first = hf.sort_values("pub_date").drop_duplicates("tender_id").set_index("tender_id")
    byref = hf.set_index("notice_ref")
    rows = []
    for r in sig.itertuples():
        src = byref.loc[r.notice_ref] if isinstance(r.notice_ref, str) and r.notice_ref in byref.index else \
            first.loc[str(r.tender_id)] if str(r.tender_id) in first.index else None
        if src is None:
            continue
        if isinstance(src, pd.DataFrame):
            src = src.iloc[0]
        s = src.pub_date
        if pd.isna(s):  # no publication date, so no dated alert
            continue
        ws, we = window(r.type, getattr(r, "expected", None), s)
        cpv = str(getattr(r, "cpv", "") or "")
        cpvs = [cpv] if re.match(r"^\d{8}", cpv) else ([] if src.cpv_codes is None else [str(c) for c in src.cpv_codes])
        rows.append({"rule": f"R6_doc_{r.type}", "buyer_key": src.buyer_key, "cpvs": cpvs, "signal_date": s,
                     "window_start": ws, "window_end": we, "source_pub_no": str(src.name if isinstance(src.name, str) else r.notice_ref),
                     "source_procedure_id": None, "buyer_name": src.buyer_name, "buyer_country": iso3(src.country),
                     "title": src.title,
                     "evidence": f"document '{r.filename}' of {r.notice_ref} ({s:%Y-%m-%d}) says: \"{r.quote[:220]}\""
                                 f" -> {r.object} (CPV {cpv})"})
    return pd.DataFrame(rows)


if __name__ == "__main__":
    P = build()
    print(P.rule.value_counts())
    P.to_parquet(os.path.join(ROOT, "data", "out", "doc_predictions.parquet"), index=False)
