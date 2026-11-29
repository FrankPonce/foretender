"""Independent proof that an EIB summary sheet was public before the tender: the Internet Archive.

For each case candidate (data/out/r9_case_candidates.csv) look up the earliest archived copy of the sheet,
read the release date printed in that copy, and check it is earlier than the TED call we matched.

    python src/funding/wayback.py [N]     # top N candidates (default 25) -> data/out/r9_wayback.csv
"""
import json
import os
import re
import sys
import time
import urllib.request
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
from eib_fetch import to_text  # noqa: E402

OUT = Path(os.environ.get("R9_OUT", Path(__file__).resolve().parents[2] / "data" / "out"))
PATTERNS = ["www.eib.org/en/projects/pipelines/all/{id}", "www.eib.org/en/projects/all/{id}",
            "www.eib.org/projects/pipelines/all/{id}", "www.eib.org/en/projects/pipelines/{id}"]
UA = {"User-Agent": "Mozilla/5.0 (research; tender-foresight hackathon)"}


def get(url, tries=3):
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
                return r.read().decode("utf-8", errors="replace")
        except Exception:  # noqa: BLE001
            if i == tries - 1:
                return None
            time.sleep(3 * (i + 1))


def earliest(eib_id):
    best = None
    for p in PATTERNS:
        q = ("https://web.archive.org/cdx/search/cdx?url=" + p.format(id=eib_id)
             + "&output=json&limit=1&fl=timestamp,original&filter=statuscode:200")
        txt = get(q)
        rows = json.loads(txt)[1:] if txt and txt.strip().startswith("[") else []
        if rows and (best is None or rows[0][0] < best[0]):
            best = rows[0]
        time.sleep(1)
    return best


def main(n=25):
    c = pd.read_csv(OUT / "r9_case_candidates.csv", parse_dates=["release_date", "named_date"]).head(n)
    res = []
    for r in c.itertuples():
        e = earliest(r.eib_id)
        rec = {"eib_id": r.eib_id, "title": r.title, "release_date": r.release_date.date(),
               "named_pub_no": r.named_pub_no, "named_date": r.named_date.date(),
               "snapshot": None, "snapshot_date": None, "release_date_in_snapshot": None}
        if e:
            ts, orig = e
            rec["snapshot"] = f"https://web.archive.org/web/{ts}/{orig}"
            rec["snapshot_date"] = pd.Timestamp(ts[:8]).date()
            page = get(f"https://web.archive.org/web/{ts}id_/{orig}")
            m = re.search(r"Release date:?\s*\n\s*(\d{1,2} \w+ \d{4})", to_text(page or ""))
            if m:
                rec["release_date_in_snapshot"] = pd.to_datetime(m.group(1), format="%d %B %Y").date()
        rec["archived_before_call"] = bool(rec["snapshot_date"] and rec["snapshot_date"] < rec["named_date"])
        rec["release_date_unchanged"] = rec["release_date_in_snapshot"] == rec["release_date"]
        print(rec, flush=True)
        res.append(rec)
    pd.DataFrame(res).to_csv(OUT / "r9_wayback.csv", index=False)


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 25)
