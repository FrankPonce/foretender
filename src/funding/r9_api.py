"""R9 via the TED Search API: does a tender naming the EIB project appear before or after the sheet?

No local TED copy and no buyer matching: for each EIB sheet with distinctive project words, search TED full
text for those words among notices from the promoter's country, 24 months either side of the release date.

Explicit rules:
  * project words   from r9_eib.name_words (>= 5 letters, not generic, not in the promoter's name)
  * abstain         if the words hit more than MAX_HITS notices in the 48 months: a place or common word,
                    not a project name
  * outcome         first contract notice naming the project after the release (named hit) and the same in
                    the 24 months before (control). Prior information notices are counted separately.

    python src/funding/r9_api.py           # -> data/out/r9_api.jsonl (resumable), r9_api_summary.csv
"""
import json
import os
import sys
import time
import urllib.request
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
import r9_eib  # noqa: E402

OUT = Path(os.environ.get("R9_OUT", r9_eib.ROOT / "data" / "out"))
API = "https://api.ted.europa.eu/v3/notices/search"
MAX_HITS = 30
DATA_START, DATA_END = pd.Timestamp("2018-01-01"), pd.Timestamp("2026-11-27")
COMPETITION = {"cn-standard", "cn-social", "cn-desg", "subco", "qu-sy"}
PLANNING = {"pin-only", "pin-buyer", "pin-rtl", "pin-cfc-standard", "pin-cfc-social", "pin-tran", "pmc"}
W = pd.DateOffset(months=24)


def search(query, limit=100, tries=4):
    body = json.dumps({"query": query, "limit": limit, "fields": [
        "publication-number", "publication-date", "notice-type", "notice-title", "buyer-name"]}).encode()
    for i in range(tries):
        try:
            req = urllib.request.Request(API, data=body, headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.loads(r.read())
        except Exception as e:  # noqa: BLE001
            if i == tries - 1:
                return {"error": repr(e)[:200]}
            time.sleep(5 * (i + 1))


def first_text(v):
    if isinstance(v, dict):
        for lang in ("eng", "fra", "deu", "spa", "ita"):
            if lang in v:
                x = v[lang]
                return x[0] if isinstance(x, list) else x
        x = next(iter(v.values()), None)
        return x[0] if isinstance(x, list) else x
    return v


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    s = r9_eib.load_signals()
    s = s[(s.name_words.str.len() > 0) & (s.release_date - W >= DATA_START) & (s.release_date + W <= DATA_END)]
    path = OUT / "r9_api.jsonl"
    done = {json.loads(l)["eib_id"] for l in open(path)} if path.exists() else set()
    todo = s[~s.eib_id.isin(done)].head(int(os.environ.get("R9_API_LIMIT", 10**9)))
    print(f"{len(s)} observable sheets with project words, {len(todo)} to query", flush=True)
    with open(path, "a") as f:
        for n, r in enumerate(todo.itertuples(), 1):
            ft = " OR ".join(f'FT~"{w}"' for w in r.name_words)  # FT~("a" OR "b") is mis-parsed by the API
            lo = (r.release_date - W).strftime("%Y%m%d")
            hi = (r.release_date + W).strftime("%Y%m%d")
            q = f"({ft}) AND buyer-country={r.country} AND publication-date>={lo} AND publication-date<={hi}"
            d = search(q)
            rec = {"eib_id": r.eib_id, "query": q, "total": d.get("totalNoticeCount"), "error": d.get("error")}
            rec["notices"] = [{"pub_no": x.get("publication-number"), "date": (x.get("publication-date") or "")[:10],
                               "type": x.get("notice-type"), "title": first_text(x.get("notice-title")),
                               "buyer": first_text(x.get("buyer-name"))} for x in d.get("notices", [])]
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            f.flush()
            if n % 50 == 0:
                print(f"{n}/{len(todo)}", flush=True)
            time.sleep(1.0)
    summarise(s)


def summarise(s):
    A = pd.DataFrame([json.loads(l) for l in open(OUT / "r9_api.jsonl")])
    A = A.merge(s[["eib_id", "title", "promoter", "country", "release_date", "split", "ojeu_stated", "eib_finance"]]
                if "split" in s else s[["eib_id", "title", "promoter", "country", "release_date", "ojeu_stated", "eib_finance"]],
                on="eib_id")
    if "split" not in A:
        A["split"] = (A.release_date <= r9_eib.CAL_END).map({True: "calibration", False: "test"})
    rows = []
    for r in A.itertuples():
        if r.error or r.total is None:
            continue
        st = "abstain" if r.total > MAX_HITS else "scored"
        x = r.release_date
        ns = pd.DataFrame(r.notices or [], columns=["pub_no", "date", "type", "title", "buyer"])
        ns["date"] = pd.to_datetime(ns.date)
        comp = ns[ns.type.isin(COMPETITION)]
        plan = ns[ns.type.isin(PLANNING)]
        ca, cb = comp[comp.date > x].sort_values("date"), comp[comp.date <= x]
        first = ca.iloc[0] if len(ca) else None
        pin = plan[(plan.date < first.date)] if first is not None else plan.iloc[:0]
        rows.append({"eib_id": r.eib_id, "title": r.title, "promoter": r.promoter, "country": r.country,
                     "release_date": x.date(), "split": r.split, "ojeu_stated": r.ojeu_stated,
                     "eib_finance": r.eib_finance, "status": st, "total": r.total,
                     "named_before": len(cb), "named_after": len(ca),
                     "first_after_pub_no": None if first is None else first.pub_no,
                     "first_after_date": None if first is None else first.date.date(),
                     "first_after_title": None if first is None else first.title,
                     "first_after_buyer": None if first is None else first.buyer,
                     "pin_before_first": len(pin) > 0,
                     "before_list": "; ".join(f"{a.pub_no} {a.date.date()} {a.title}" for a in cb.head(3).itertuples())})
    S = pd.DataFrame(rows)
    S.to_csv(OUT / "r9_api_scored.csv", index=False)
    out = {}
    for name, X in [("calibration", S[S.split == "calibration"]), ("test", S[S.split == "test"]), ("all", S),
                    ("all, sheet states OJEU tendering", S[S.ojeu_stated])]:
        Y = X[X.status == "scored"]
        anyn = Y[(Y.named_before + Y.named_after) > 0]
        out[name] = {"sheets queried": len(X), "abstained (words not distinctive)": (X.status == "abstain").sum(),
                     "scored": len(Y), "named call after (24 m)": (Y.named_after > 0).mean(),
                     "named call before (24 m, control)": (Y.named_before > 0).mean(),
                     "named calls after / before": Y.named_after.sum() / max(Y.named_before.sum(), 1),
                     "projects with any named call": len(anyn),
                     "  share where EIB sheet was late": (anyn.named_before > 0).mean() if len(anyn) else None,
                     "named hits with no named PIN first": int(((Y.named_after > 0) & ~Y.pin_before_first).sum())}
    T = pd.DataFrame(out)
    T.to_csv(OUT / "r9_api_summary.csv")
    print(T.to_string())


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "summary":
        summarise(r9_eib.load_signals())
    else:
        main()
