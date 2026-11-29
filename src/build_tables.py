"""Normalise raw TED API JSONL into one flat notice-level parquet table (data/ted/notices.parquet).

Every column is derived by an explicit, documented rule so a flagged tender can be traced back
to the exact eForms business terms (BT-xx) that produced it.
"""
import glob
import gzip
import json
import os
import re
import sys
import unicodedata
from concurrent.futures import ProcessPoolExecutor

import pandas as pd

ROOT = os.path.join(os.path.dirname(__file__), "..")
RAW = os.path.join(ROOT, "data", "ted", "raw")
OUT = os.path.join(ROOT, "data", "ted", "notices.parquet")

LANG_PREF = ["eng", "fin", "swe", "deu", "fra", "spa", "ita", "nld", "pol", "por"]
UNIT_MONTHS = {"MONTH": 1.0, "YEAR": 12.0, "DAY": 1 / 30.4375, "WEEK": 7 / 30.4375}


def ml(v):
    """Pick one string from a TED multilingual value ({lang: str|[str]})."""
    if v is None:
        return None, None
    if isinstance(v, str):
        return v, None
    if isinstance(v, list):
        return (v[0] if v else None), None
    if isinstance(v, dict) and v:
        lang = next((l for l in LANG_PREF if l in v), next(iter(v)))
        x = v[lang]
        if isinstance(x, list):
            x = next((s for s in x if s), None)
        return x, lang
    return None, None


def ml_all(v):
    """All distinct strings of a multilingual list field, any language."""
    out = []
    if isinstance(v, dict):
        for x in v.values():
            for s in x if isinstance(x, list) else [x]:
                if s and s not in out:
                    out.append(s)
    elif isinstance(v, list):
        out = [s for s in dict.fromkeys(v) if s]
    return out


def d10(s):
    return s[:10] if isinstance(s, str) and len(s) >= 10 else None


def first(v):
    if isinstance(v, list):
        return v[0] if v else None
    return v


def norm_name(s):
    if not isinstance(s, str) or not s:
        return None
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[^a-z0-9]+", " ", s).strip()
    return s or None


def norm_id(s):
    if not s:
        return None
    k = re.sub(r"[^0-9A-Z]", "", str(s).upper())
    m = re.match(r"^[A-Z]+(\d{6,}[0-9A-Z]*)$", k)  # strip scheme/country prefixes: FI, REGON, NIP, VAT...
    if m:
        k = m.group(1)
    if sum(ch.isdigit() for ch in k) < 4:  # placeholders like "COM", "N/A" -> fall back to the name
        return None
    return k


def to_float(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def parse(r):
    name, _ = ml(r.get("organisation-name-buyer"))
    title, tlang = ml(r.get("title-proc"))
    desc, _ = ml(r.get("description-proc"))
    country = first(r.get("buyer-country"))
    oid = norm_id(first(r.get("organisation-identifier-buyer")))
    nname = norm_name(name)
    buyer_key = f"{country}|id:{oid}" if oid else (f"{country}|nm:{nname}" if nname else None)

    durs = []
    for d in r.get("BT-36-Lot") or []:
        if isinstance(d, dict) and d.get("unit") in UNIT_MONTHS and to_float(d.get("value")) is not None:
            durs.append(to_float(d["value"]) * UNIT_MONTHS[d["unit"]])
    ends = sorted(filter(None, map(d10, r.get("BT-537-Lot") or [])))
    starts = sorted(filter(None, map(d10, r.get("BT-536-Lot") or [])))
    renewals = [int(x) for x in (r.get("BT-58-Lot") or []) if str(x).isdigit()]

    # BT-759 counts are paired index-by-index with their submission type; 'tenders' = all tenders received
    codes = r.get("received-submissions-type-code") or []
    vals = r.get("BT-759-LotResult") or []
    bids = [int(v) for c, v in zip(codes, vals) if c == "tenders" and str(v).isdigit()]

    status = r.get("BT-142-LotResult") or []
    fa = [x for x in (r.get("BT-765-Lot") or []) if x and x != "none"]
    dps = [x for x in (r.get("BT-766-Lot") or []) if x and x != "none"]
    rec = r.get("recurrence-lot") or []
    concl = sorted(filter(None, map(d10, r.get("contract-conclusion-date") or [])))
    deadlines = sorted(filter(None, map(d10, r.get("deadline-receipt-tender-date-lot") or [])))
    winners = ml_all(r.get("winner-name"))
    links = set()
    for k in ("previous-planning-identifier-lot", "previous-notice-id-proc",
              "modification-previous-notice-identifier", "framework-notice-id", "BT-1252-Procedure",
              "direct-award-justification-previous-procedure-identifier-proct"):
        for x in r.get(k) or []:
            if x:
                links.add(str(x))
    cpvs = list(dict.fromkeys(r.get("classification-cpv") or []))
    return {
        "pub_no": r.get("publication-number"),
        "form_type": r.get("form-type"),
        "notice_type": r.get("notice-type"),
        "subtype": r.get("notice-subtype"),
        "pub_date": d10(r.get("publication-date")),
        "procedure_id": r.get("procedure-identifier"),
        "procedure_type": r.get("procedure-type"),
        "buyer_key": buyer_key,
        "buyer_name": name,
        "buyer_oid": oid,
        "buyer_country": country,
        "buyer_city": ml(r.get("buyer-city"))[0],
        "buyer_legal_type": first(r.get("buyer-legal-type")),
        "main_activity": first(r.get("main-activity")),
        "nuts": first(r.get("place-of-performance-subdiv-proc") or r.get("place-of-performance-subdiv-lot")),
        "title": title,
        "title_lang": tlang,
        "description": (desc or "")[:3000] or None,
        "cpv_main": first(r.get("main-classification-proc")) or (cpvs[0] if cpvs else None),
        "cpvs": cpvs,
        "n_lots": len(r.get("identifier-lot") or []),
        "est_value": to_float(r.get("estimated-value-proc")),
        "est_cur": first(r.get("estimated-value-cur-proc")),
        "total_value": to_float(r.get("total-value")),
        "total_cur": first(r.get("total-value-cur")),
        "duration_m_max": max(durs) if durs else None,
        "start_min": starts[0] if starts else None,
        "end_max": ends[-1] if ends else None,
        "max_renewals": max(renewals) if renewals else None,
        "renewal_desc": (ml_all(r.get("BT-57-Lot")) or [None])[0],
        "option_desc": (ml_all(r.get("option-description-lot")) or [None])[0],
        "recurrent": any(x is True for x in rec),
        "recurrence_desc": (ml_all(r.get("recurrence-description-lot")) or [None])[0],
        "future_notice": d10(r.get("future-notice")),
        "framework": bool(fa),
        "framework_kind": fa[0] if fa else None,
        "dps": bool(dps),
        "eu_funds": bool(r.get("eu-funds-programme-lot")),
        "bids_min": min(bids) if bids else None,
        "bids_max": max(bids) if bids else None,
        "n_lot_results": len(status),
        "n_lot_won": sum(s == "selec-w" for s in status),
        "n_lot_closed_nw": sum(s == "clos-nw" for s in status),
        "n_lot_open_nw": sum(s == "open-nw" for s in status),
        "winners": winners[:20],
        "winner_ids": list(dict.fromkeys(r.get("winner-identifier") or []))[:20],
        "winner_countries": list(dict.fromkeys(r.get("winner-country") or [])),
        "winner_sizes": list(dict.fromkeys(r.get("winner-size") or [])),
        "conclusion_min": concl[0] if concl else None,
        "deadline_min": deadlines[0] if deadlines else None,
        "links": sorted(links),
        "modification_desc": (ml_all(r.get("modification-description")) or [None])[0],
        "modification_reason": (ml_all(r.get("modification-reason-description")) or [None])[0],
    }


def parse_file(path):
    rows = []
    with gzip.open(path, "rt", encoding="utf-8") as f:
        for line in f:
            rows.append(parse(json.loads(line)))
    return rows


def main():
    files = sorted(glob.glob(os.path.join(RAW, "*.jsonl.gz")))
    print(f"{len(files)} files", flush=True)
    rows = []
    with ProcessPoolExecutor(min(12, os.cpu_count() or 4)) as ex:
        for part in ex.map(parse_file, files):
            rows.extend(part)
    df = pd.DataFrame(rows).drop_duplicates("pub_no")
    for c in ("pub_date", "start_min", "end_max", "future_notice", "conclusion_min", "deadline_min"):
        df[c] = pd.to_datetime(df[c], errors="coerce")
    df.to_parquet(OUT, index=False)
    print(df.shape, df.pub_date.min(), df.pub_date.max(), flush=True)
    print(df.form_type.value_counts().to_string())


if __name__ == "__main__":
    sys.exit(main())
