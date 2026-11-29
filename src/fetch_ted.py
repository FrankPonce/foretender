"""Bulk-pull TED eForms notices (all form types except corrigenda) via the public v3 search API.

One gzipped JSONL file per 7-day window in data/ted/raw/. Resumable: finished windows are skipped.
Usage: uv run python src/fetch_ted.py [start YYYY-MM-DD] [end YYYY-MM-DD] [workers]
"""
import datetime as dt
import gzip
import json
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

import requests

sys.path.insert(0, os.path.dirname(__file__))
from ted_fields import FIELDS  # noqa: E402

API = "https://api.ted.europa.eu/v3/notices/search"
OUT = os.path.join(os.path.dirname(__file__), "..", "data", "ted", "raw")
LIMIT = 10000 // (len(FIELDS) + 1)


def post(session, body):
    for attempt in range(8):
        try:
            r = session.post(API, json=body, timeout=120)
            if r.status_code == 200:
                return r.json()
            if r.status_code in (429, 500, 502, 503, 504):
                time.sleep(2 ** attempt)
                continue
            raise RuntimeError(f"{r.status_code}: {r.text[:300]}")
        except requests.RequestException:
            time.sleep(2 ** attempt)
    raise RuntimeError("too many retries")


def fetch_window(start: dt.date, end: dt.date) -> str:
    name = f"{start:%Y%m%d}_{end:%Y%m%d}.jsonl.gz"
    path = os.path.join(OUT, name)
    if os.path.exists(path):
        return f"skip {name}"
    q = f"publication-date>={start:%Y%m%d} AND publication-date<={end:%Y%m%d} AND NOT form-type=change"
    body = {"query": q, "fields": FIELDS, "limit": LIMIT, "paginationMode": "ITERATION"}
    s = requests.Session()
    n, total = 0, None
    tmp = path + ".tmp"
    with gzip.open(tmp, "wt", encoding="utf-8") as f:
        while True:
            d = post(s, body)
            total = d.get("totalNoticeCount", total)
            notices = d.get("notices") or []
            for x in notices:
                x.pop("links", None)
                f.write(json.dumps(x, ensure_ascii=False) + "\n")
            n += len(notices)
            tok = d.get("iterationNextToken")
            if not notices or not tok:
                break
            body["iterationNextToken"] = tok
    if total is not None and n < total * 0.98:
        os.remove(tmp)
        raise RuntimeError(f"{name}: got {n} of {total}")
    os.replace(tmp, path)
    return f"done {name} {n}/{total}"


def main():
    start = dt.date.fromisoformat(sys.argv[1]) if len(sys.argv) > 1 else dt.date(2022, 11, 14)
    end = dt.date.fromisoformat(sys.argv[2]) if len(sys.argv) > 2 else dt.date(2026, 11, 28)
    workers = int(sys.argv[3]) if len(sys.argv) > 3 else 6
    os.makedirs(OUT, exist_ok=True)
    windows = []
    d = start
    while d <= end:
        e = min(d + dt.timedelta(days=6), end)
        windows.append((d, e))
        d = e + dt.timedelta(days=1)
    windows.reverse()  # newest first: the ground-truth year lands earliest
    t0 = time.time()
    with ThreadPoolExecutor(workers) as ex:
        futs = {ex.submit(fetch_window, a, b): (a, b) for a, b in windows}
        for i, fu in enumerate(as_completed(futs), 1):
            try:
                msg = fu.result()
            except Exception as err:  # noqa: BLE001
                msg = f"FAIL {futs[fu]} {err}"
            print(f"[{i}/{len(windows)} {time.time() - t0:.0f}s] {msg}", flush=True)


if __name__ == "__main__":
    main()
