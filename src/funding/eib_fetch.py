"""Fetch EIB project summary sheets (public, eib.org) into data/eib/.

The EIB publishes a summary sheet for every project it considers financing, usually months before the
promoter starts procuring. Each sheet carries a release date (the day it became public), the promoter,
the total cost and a description of what will be built or bought. That release date is the signal date.

    python src/funding/eib_fetch.py list      # all projects (list endpoint, ~17k rows)
    python src/funding/eib_fetch.py details   # summary sheet per project, resumable

Polite: 3 parallel requests, retries with backoff. Output: data/eib/projects.jsonl, data/eib/sheets.jsonl.
"""
import html
import json
import re
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

OUT = Path(__file__).resolve().parents[2] / "data" / "eib"
LIST_URL = "https://www.eib.org/page-provider/projects/list?pageNumber={p}&itemPerPage=1000&pageable=true&sortColumn=id"
SHEET_URL = "https://www.eib.org/en/projects/all/{id}"
UA = {"User-Agent": "Mozilla/5.0 (research; tender-foresight hackathon)"}

# TED covers the EU/EEA (+ a few others). Keep projects located there.
EUROPE = {
    "Austria", "Belgium", "Bulgaria", "Croatia", "Cyprus", "Czechia", "Czech Republic", "Denmark", "Estonia",
    "Finland", "France", "Germany", "Greece", "Hungary", "Ireland", "Italy", "Latvia", "Lithuania",
    "Luxembourg", "Malta", "Netherlands", "Poland", "Portugal", "Romania", "Slovakia", "Slovenia", "Spain",
    "Sweden", "The Netherlands", "Norway", "Iceland", "Liechtenstein",
}


def get(url, tries=4):
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
                return r.read().decode("utf-8", errors="replace")
        except Exception as e:  # noqa: BLE001
            if i == tries - 1:
                raise
            time.sleep(2 * (i + 1))
    return None


def fetch_list():
    OUT.mkdir(parents=True, exist_ok=True)
    rows, p = [], 0
    while True:
        d = json.loads(get(LIST_URL.format(p=p)))
        rows += d["data"]
        print(f"page {p}: {len(rows)}/{d['totalItems']}", flush=True)
        if not d["data"] or len(rows) >= d["totalItems"]:
            break
        p += 1
    with open(OUT / "projects.jsonl", "w") as f:
        for r in rows:
            tags = r.get("primaryTags") or []
            info = r.get("additionalInformation") or [None, None, None, None]
            f.write(json.dumps({
                "id": r["id"], "title": r["title"], "description": r.get("description"),
                "countries": [t["label"] for t in tags if t.get("subType") == "countries"],
                "sectors": [t["label"] for t in tags if t.get("subType") == "sectors"],
                "status": info[0], "status_date": info[1], "total_cost": info[2], "eib_signed": info[3],
            }, ensure_ascii=False) + "\n")


def to_text(page):
    page = re.sub(r"<script.*?</script>|<style.*?</style>", "", page, flags=re.S)
    t = html.unescape(re.sub(r"<[^>]+>", "\n", page))
    return re.sub(r"\n\s*\n+", "\n", t)


FIELDS = ["Release date", "Status", "Reference", "Project name", "Promoter - financial intermediary",
          "Proposed EIB finance (Approximate amount)", "Total cost (Approximate amount)", "Location",
          "Sector(s)", "Description", "Objectives", "Environmental aspects", "Procurement"]


def parse_sheet(pid, page):
    t = to_text(page)
    i = t.find("SUMMARY SHEET")
    if i < 0:
        return {"id": pid, "error": "no summary sheet"}
    body = t[i:]
    end = min([j for j in (body.find("Comments\n"), body.find("Related documents"), body.find("Disclaimer"))
               if j > 0] or [len(body)])
    body = body[:end]
    lines = [l.strip() for l in body.split("\n") if l.strip()]
    rec = {"id": pid}
    m = re.search(r"Release date\n\s*(\d{1,2} \w+ \d{4})", body)
    rec["release_date"] = m.group(1) if m else None
    # status history: "Under appraisal | 30/09/2026", "Approved | 12/12/2026", "Signed | ..."
    rec["status_history"] = re.findall(
        r"(Under appraisal|Approved|Signed|Partially Disbursed|Fully Disbursed|Cancelled|Withdrawn|Completed)"
        r"\s*\n?\s*\|\s*\n?\s*(\d{2}/\d{2}/\d{4})", body)
    try:
        k = lines.index("Promoter - financial intermediary")
        # layout: Project name / Promoter label / <name> / <promoter>
        rec["promoter"] = lines[k + 2] if lines[k - 1] == "Project name" else lines[k + 1]
    except (ValueError, IndexError):
        rec["promoter"] = None
    rec["text"] = "\n".join(lines)[:12000]
    return rec


def fetch_details(limit=None):
    projects = [json.loads(l) for l in open(OUT / "projects.jsonl")]
    todo = [p for p in projects if set(p["countries"]) & EUROPE
            and p["status_date"] and int(p["status_date"][-4:]) >= 2016]
    done_path = OUT / "sheets.jsonl"
    done = set()
    if done_path.exists():
        done = {json.loads(l)["id"] for l in open(done_path)}
    todo = [p for p in todo if p["id"] not in done][:limit]
    print(f"{len(todo)} sheets to fetch ({len(done)} done)", flush=True)

    def one(p):
        try:
            return parse_sheet(p["id"], get(SHEET_URL.format(id=p["id"])))
        except Exception as e:  # noqa: BLE001
            return {"id": p["id"], "error": repr(e)[:200]}

    with open(done_path, "a") as f, ThreadPoolExecutor(3) as ex:
        for n, rec in enumerate(ex.map(one, todo), 1):
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            if n % 200 == 0:
                f.flush()
                print(f"{n}/{len(todo)}", flush=True)


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "list"
    if cmd == "list":
        fetch_list()
    else:
        fetch_details(int(sys.argv[2]) if len(sys.argv) > 2 else None)
