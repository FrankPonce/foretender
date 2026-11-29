"""Pull UK Find a Tender (FTS) OCDS release packages, all stages, 2021-01 -> now. Keyless, OGL v3.

Respects 429 Retry-After. One gz JSONL per month in data/uk/fts/. Resumable per month.
Usage: uv run python src/fetch_fts.py 2021-01 2026-11
"""
import datetime as dt
import gzip
import json
import os
import sys
import time

import requests

ROOT = os.path.join(os.path.dirname(__file__), "..")
OUT = os.environ.get("FTS_OUT") or os.path.join(ROOT, "data", "uk", "fts")
API = "https://www.find-tender.service.gov.uk/api/1.0/ocdsReleasePackages"


def get(s, params, url=API):
    for attempt in range(10):
        r = s.get(url, params=params, timeout=120)
        if r.status_code == 200:
            return r.json()
        if r.status_code == 429:
            time.sleep(int(r.headers.get("Retry-After", "30")) + 1)
            continue
        if r.status_code >= 500:
            time.sleep(10 * (attempt + 1))
            continue
        raise RuntimeError(f"{r.status_code} {r.text[:200]}")
    raise RuntimeError("retries exhausted")


def month(y, m):
    a = dt.datetime(y, m, 1)
    b = dt.datetime(y + (m == 12), m % 12 + 1, 1) - dt.timedelta(seconds=1)
    path = os.path.join(OUT, f"{y:04d}-{m:02d}.jsonl.gz")
    if os.path.exists(path):
        return f"skip {y}-{m:02d}"
    s = requests.Session()
    s.headers["User-Agent"] = "research-backtest/0.1"
    params = {"updatedFrom": a.strftime("%Y-%m-%dT%H:%M:%S"), "updatedTo": b.strftime("%Y-%m-%dT%H:%M:%S"),
              "limit": 100}
    n, url = 0, API
    with gzip.open(path + ".tmp", "wt", encoding="utf-8") as f:
        while True:
            d = get(s, params, url)
            for rel in d.get("releases", []):
                f.write(json.dumps(rel, ensure_ascii=False) + "\n")
                n += 1
            nxt = (d.get("links") or {}).get("next")
            if not nxt or not d.get("releases"):
                break
            url, params = nxt, None
            time.sleep(0.3)
    os.replace(path + ".tmp", path)
    return f"done {y}-{m:02d}: {n} releases"


def main():
    a, b = sys.argv[1], sys.argv[2]
    y, m = map(int, a.split("-"))
    y2, m2 = map(int, b.split("-"))
    os.makedirs(OUT, exist_ok=True)
    while (y, m) <= (y2, m2):
        try:
            print(month(y, m), flush=True)
        except Exception as e:  # noqa: BLE001
            print(f"FAIL {y}-{m:02d}: {e!r}", flush=True)
        m += 1
        if m == 13:
            y, m = y + 1, 1


if __name__ == "__main__":
    main()
