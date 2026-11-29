"""Parse TED eForms XML (bulk monthly packages) into notice-level and lot-level tables.

Streams https://ted.europa.eu/packages/monthly/YYYY-MM (tar.gz of XML) without extracting to
disk. Old-schema notices (TED_EXPORT R2.0.9) are skipped here; eForms only.
Columns of the notice table match build_tables.py so the harness can run on either source.

Usage: uv run python src/ted_xml.py 2022-11 2026-10 [workers]
"""
from __future__ import annotations

import datetime as dt
import io
import os
import re
import sys
import tarfile
import time
from concurrent.futures import ProcessPoolExecutor, as_completed

import pandas as pd
import requests
from lxml import etree

sys.path.insert(0, os.path.dirname(__file__))
from build_tables import norm_id, norm_name, UNIT_MONTHS, LANG_PREF  # noqa: E402

ROOT = os.path.join(os.path.dirname(__file__), "..")
PKG = os.path.join(ROOT, "data", "ted", "pkg")
OUTD = os.path.join(ROOT, "data", "ted", "xml")

NS = {
    "cac": "urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2",
    "cbc": "urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2",
    "efac": "http://data.europa.eu/p27/eforms-ubl-extension-aggregate-components/1",
    "efbc": "http://data.europa.eu/p27/eforms-ubl-extension-basic-components/1",
    "efext": "http://data.europa.eu/p27/eforms-ubl-extensions/1",
    "ext": "urn:oasis:names:specification:ubl:schema:xsd:CommonExtensionComponents-2",
}
EXT = "ext:UBLExtensions/ext:UBLExtension/ext:ExtensionContent/efext:EformsExtension"
L3 = {"ENG": "eng", "FIN": "fin", "SWE": "swe", "DEU": "deu", "FRA": "fra", "SPA": "spa", "ITA": "ita",
      "NLD": "nld", "POL": "pol", "POR": "por"}
LANG_RANK = {l.upper(): i for i, l in enumerate(LANG_PREF)}


def T(el, path):
    x = el.find(path, NS)
    return x.text.strip() if x is not None and x.text else None


def TA(el, path):
    return [x.text.strip() for x in el.findall(path, NS) if x.text and x.text.strip()]


def TL(el, path):
    """Best-language text among repeated multilingual elements."""
    xs = [x for x in el.findall(path, NS) if x.text and x.text.strip()]
    if not xs:
        return None
    xs.sort(key=lambda x: LANG_RANK.get((x.get("languageID") or "").upper(), 99))
    return xs[0].text.strip()


def d10(s):
    return s[:10] if s and len(s) >= 10 and s[4] == "-" else None


def fnum(s):
    try:
        return float(s)
    except (TypeError, ValueError):
        return None


def months(el):
    if el is None or not el.text:
        return None
    u = el.get("unitCode")
    v = fnum(el.text)
    return v * UNIT_MONTHS[u] if u in UNIT_MONTHS and v is not None else None


def pubno(s):
    if not s:
        return None
    m = re.match(r"0*(\d+)-(\d{4})", s)
    return f"{m.group(1)}-{m.group(2)}" if m else s


R2_MODE = os.environ.get("TED_R2") == "1"


def parse_xml(data: bytes):
    root = etree.fromstring(data)
    tag = etree.QName(root).localname
    if tag == "TED_EXPORT":
        if R2_MODE:
            from ted_r2 import parse_r2
            return parse_r2(root)
        return None, []
    if R2_MODE:
        return None, []
    ext = root.find(EXT, NS)
    if ext is None:
        return None, []
    orgs = {}
    for o in ext.findall("efac:Organizations/efac:Organization", NS):
        c = o.find("efac:Company", NS)
        if c is None:
            continue
        oid = T(c, "cac:PartyIdentification/cbc:ID")
        orgs[oid] = {
            "name": TL(c, "cac:PartyName/cbc:Name"),
            "cid": T(c, "cac:PartyLegalEntity/cbc:CompanyID"),
            "country": T(c, "cac:PostalAddress/cac:Country/cbc:IdentificationCode"),
            "city": T(c, "cac:PostalAddress/cbc:CityName"),
            "nuts": T(c, "cac:PostalAddress/cbc:CountrySubentityCode"),
            "size": T(c, "efbc:CompanySizeCode"),
        }
    ntc = root.find("cbc:NoticeTypeCode", NS)
    form = ntc.get("listName") if ntc is not None else None
    ntype = ntc.text.strip() if ntc is not None and ntc.text else None
    pub = ext.find("efac:Publication", NS)
    pno = pubno(T(pub, "efbc:NoticePublicationID")) if pub is not None else None
    pdate = d10(T(pub, "efbc:PublicationDate")) if pub is not None else None

    cp = root.find("cac:ContractingParty", NS)
    b = {}
    if cp is not None:
        b = orgs.get(T(cp, "cac:Party/cac:PartyIdentification/cbc:ID"), {})
    oid = norm_id(b.get("cid"))
    nname = norm_name(b.get("name"))
    country = b.get("country")
    buyer_key = f"{country}|id:{oid}" if oid else (f"{country}|nm:{nname}" if nname else None)

    pp = root.find("cac:ProcurementProject", NS)
    cpvs = []
    if pp is not None:
        cpvs = TA(pp, "cac:MainCommodityClassification/cbc:ItemClassificationCode") + \
               TA(pp, "cac:AdditionalCommodityClassification/cbc:ItemClassificationCode")

    # ---------------- lots
    lots = []
    for lot in root.findall("cac:ProcurementProjectLot", NS):
        lp = lot.find("cac:ProcurementProject", NS)
        tt = lot.find("cac:TenderingTerms", NS)
        tp = lot.find("cac:TenderingProcess", NS)
        L = {"lot_id": T(lot, "cbc:ID")}
        if lp is not None:
            per = lp.find("cac:PlannedPeriod", NS)
            L["lot_title"] = TL(lp, "cbc:Name")
            L["lot_cpvs"] = TA(lp, "cac:MainCommodityClassification/cbc:ItemClassificationCode") + \
                TA(lp, "cac:AdditionalCommodityClassification/cbc:ItemClassificationCode")
            L["duration_m"] = months(per.find("cbc:DurationMeasure", NS)) if per is not None else None
            L["start"] = d10(T(per, "cbc:StartDate")) if per is not None else None
            L["end"] = d10(T(per, "cbc:EndDate")) if per is not None else None
            ce = lp.find("cac:ContractExtension", NS)
            L["max_renewals"] = fnum(T(ce, "cbc:MaximumNumberNumeric")) if ce is not None else None
            L["renewal_desc"] = TL(ce, "cac:Renewal/cac:Period/cbc:Description") if ce is not None else None
            L["option_desc"] = TL(ce, "cbc:OptionsDescription") if ce is not None else None
            L["lot_est_value"] = fnum(T(lp, "cac:RequestedTenderTotal/cbc:EstimatedOverallContractAmount"))
        if tt is not None:
            L["recurrent"] = T(tt, "cbc:RecurringProcurementIndicator") == "true"
            L["recurrence_desc"] = TL(tt, "cbc:RecurringProcurementDescription")
            L["eu_funds"] = T(tt, "cbc:FundingProgramCode") not in (None, "no-eu-funds")
        if tp is not None:
            for cs in tp.findall("cac:ContractingSystem/cbc:ContractingSystemTypeCode", NS):
                if cs.get("listName") == "framework-agreement":
                    L["framework"] = cs.text if cs.text and cs.text != "none" else None
                elif cs.get("listName") == "dps-usage":
                    L["dps"] = cs.text if cs.text and cs.text != "none" else None
            L["deadline"] = d10(T(tp, "cac:TenderSubmissionDeadlinePeriod/cbc:EndDate"))
            L["prev_planning"] = TA(tp, "cac:NoticeDocumentReference/cbc:ID")
        lots.append(L)
    lot_by_id = {l["lot_id"]: l for l in lots}

    # ---------------- results
    nr = ext.find("efac:NoticeResult", NS)
    total_value = None
    if nr is not None:
        total_value = fnum(T(nr, "cbc:TotalAmount"))
        parties = {}
        for tpa in nr.findall("efac:TenderingParty", NS):
            parties[T(tpa, "cbc:ID")] = [orgs.get(x, {}) for x in TA(tpa, "efac:Tenderer/cbc:ID")]
        tenders = {}
        for lt in nr.findall("efac:LotTender", NS):
            tenders[T(lt, "cbc:ID")] = {
                "value": fnum(T(lt, "cac:LegalMonetaryTotal/cbc:PayableAmount")),
                "party": T(lt, "efac:TenderingParty/cbc:ID"),
                "lot": T(lt, "efac:TenderLot/cbc:ID"),
            }
        contracts = {}
        for sc in nr.findall("efac:SettledContract", NS):
            contracts[T(sc, "cbc:ID")] = {"concl": d10(T(sc, "cbc:IssueDate")), "award": d10(T(sc, "cbc:AwardDate")),
                                          "tenders": TA(sc, "efac:LotTender/cbc:ID")}
        for lr in nr.findall("efac:LotResult", NS):
            lid = T(lr, "efac:TenderLot/cbc:ID")
            L = lot_by_id.get(lid)
            if L is None:
                L = {"lot_id": lid}
                lots.append(L)
                lot_by_id[lid] = L
            L["result"] = T(lr, "cbc:TenderResultCode")
            for st in lr.findall("efac:ReceivedSubmissionsStatistics", NS):
                if T(st, "efbc:StatisticsCode") == "tenders":
                    L["bids"] = fnum(T(st, "efbc:StatisticsNumeric"))
            win = []
            vals = []
            for tid in TA(lr, "efac:LotTender/cbc:ID"):
                t = tenders.get(tid, {})
                vals.append(t.get("value"))
                win.extend(parties.get(t.get("party"), []))
            L["winners"] = [w.get("name") for w in win if w.get("name")]
            L["winner_ids"] = [w.get("cid") for w in win if w.get("cid")]
            L["winner_countries"] = list(dict.fromkeys(w.get("country") for w in win if w.get("country")))
            L["winner_sizes"] = list(dict.fromkeys(w.get("size") for w in win if w.get("size")))
            L["award_value"] = sum(v for v in vals if v) or None
            cids = TA(lr, "efac:SettledContract/cbc:ID")
            cc = [contracts[c] for c in cids if c in contracts]
            L["conclusion"] = min((c["concl"] for c in cc if c["concl"]), default=None)

    # ---------------- modification
    mod = ext.find("efac:ContractModification", NS)
    mod_prev = T(mod, "efbc:ChangedNoticeIdentifier") if mod is not None else None
    mod_desc = TL(mod, "efac:Change/efbc:ChangeDescription") if mod is not None else None
    mod_reason = TL(mod, "efac:ChangeReason/efbc:ReasonDescription") if mod is not None else None

    def agg(key, fn):
        v = [l[key] for l in lots if l.get(key) is not None]
        return fn(v) if v else None

    bids = [l["bids"] for l in lots if l.get("bids") is not None]
    results = [l.get("result") for l in lots if l.get("result")]
    links = sorted({x for l in lots for x in (l.get("prev_planning") or [])} |
                   ({mod_prev} if mod_prev else set()))
    rec_desc = next((l["recurrence_desc"] for l in lots if l.get("recurrence_desc")), None)
    fa = next((l["framework"] for l in lots if l.get("framework")), None)
    winners = list(dict.fromkeys(w for l in lots for w in (l.get("winners") or [])))
    row = {
        "pub_no": pno, "form_type": form, "notice_type": ntype,
        "subtype": T(ext, "efac:NoticeSubType/cbc:SubTypeCode"),
        "pub_date": pdate, "procedure_id": T(root, "cbc:ContractFolderID"),
        "procedure_type": T(root, "cac:TenderingProcess/cbc:ProcedureCode"),
        "buyer_key": buyer_key, "buyer_name": b.get("name"), "buyer_oid": oid, "buyer_country": country,
        "buyer_city": b.get("city"),
        "buyer_legal_type": T(cp, "cac:ContractingPartyType/cbc:PartyTypeCode") if cp is not None else None,
        "main_activity": T(cp, "cac:ContractingActivity/cbc:ActivityTypeCode") if cp is not None else None,
        "nuts": T(pp, "cac:RealizedLocation/cac:Address/cbc:CountrySubentityCode") if pp is not None else b.get("nuts"),
        "title": TL(pp, "cbc:Name") if pp is not None else None,
        "title_lang": None,
        "description": (TL(pp, "cbc:Description") or "")[:3000] or None if pp is not None else None,
        "cpv_main": cpvs[0] if cpvs else None,
        "cpvs": list(dict.fromkeys(cpvs + [c for l in lots for c in (l.get("lot_cpvs") or [])])),
        "n_lots": len(lots),
        "est_value": fnum(T(pp, "cac:RequestedTenderTotal/cbc:EstimatedOverallContractAmount")) if pp is not None else None,
        "est_cur": None, "total_value": total_value, "total_cur": None,
        "duration_m_max": agg("duration_m", max), "start_min": agg("start", min), "end_max": agg("end", max),
        "max_renewals": agg("max_renewals", max),
        "renewal_desc": next((l["renewal_desc"] for l in lots if l.get("renewal_desc")), None),
        "option_desc": next((l["option_desc"] for l in lots if l.get("option_desc")), None),
        "recurrent": any(l.get("recurrent") for l in lots), "recurrence_desc": rec_desc,
        "future_notice": d10(T(root, "cbc:PlannedDate")),
        "framework": fa is not None, "framework_kind": fa, "dps": any(l.get("dps") for l in lots),
        "eu_funds": any(l.get("eu_funds") for l in lots),
        "bids_min": min(bids) if bids else None, "bids_max": max(bids) if bids else None,
        "n_lot_results": len(results), "n_lot_won": sum(r == "selec-w" for r in results),
        "n_lot_closed_nw": sum(r == "clos-nw" for r in results), "n_lot_open_nw": sum(r == "open-nw" for r in results),
        "winners": winners[:20],
        "winner_ids": list(dict.fromkeys(w for l in lots for w in (l.get("winner_ids") or [])))[:20],
        "winner_countries": list(dict.fromkeys(w for l in lots for w in (l.get("winner_countries") or []))),
        "winner_sizes": list(dict.fromkeys(w for l in lots for w in (l.get("winner_sizes") or []))),
        "conclusion_min": agg("conclusion", min), "deadline_min": agg("deadline", min),
        "links": links, "modification_desc": mod_desc, "modification_reason": mod_reason,
        "relaunch": T(root, "cac:TenderingProcess/efbc:ProcedureRelaunchIndicator") == "true"
                    or bool(root.findall(".//efbc:ProcedureRelaunchIndicator[.='true']", NS)),
    }
    for l in lots:
        l["pub_no"] = pno
        l.pop("prev_planning", None)
    return row, lots


DATES = ("pub_date", "start_min", "end_max", "future_notice", "conclusion_min", "deadline_min")
LOT_DATES = ("start", "end", "deadline", "conclusion")


def month_file(month: str) -> str:
    pre = "r2_" if R2_MODE else ""
    out_n = os.path.join(OUTD, f"{pre}notices_{month}.parquet")
    if os.path.exists(out_n):
        return f"skip {month}"
    os.makedirs(PKG, exist_ok=True)
    tgz = os.path.join(PKG, f"{pre}{month}.tar.gz")
    if not os.path.exists(tgz):
        for attempt in range(5):
            try:
                with requests.get(f"https://ted.europa.eu/packages/monthly/{month}", stream=True, timeout=300) as r:
                    r.raise_for_status()
                    with open(tgz + ".tmp", "wb") as f:
                        for chunk in r.iter_content(1 << 20):
                            f.write(chunk)
                os.replace(tgz + ".tmp", tgz)
                break
            except Exception:  # noqa: BLE001
                time.sleep(10 * (attempt + 1))
        else:
            raise RuntimeError(f"download failed {month}")
    rows, lots, bad = [], [], 0
    def xml_members(fileobj):
        """Monthly packages are a tar of daily tar.gz packages of XML files: recurse."""
        with tarfile.open(fileobj=fileobj, mode="r|gz") as tf:
            for m in tf:
                if not m.isfile():
                    continue
                if m.name.endswith(".xml"):
                    yield tf.extractfile(m).read()
                elif m.name.endswith((".tar.gz", ".tgz")):
                    yield from xml_members(io.BytesIO(tf.extractfile(m).read()))

    # convert to DataFrames in chunks: Python dicts cost ~10x the memory of the columnar frame
    chunks, lchunks = [], []

    def flush():
        if rows:
            d = pd.DataFrame(rows)
            d["description"] = d.description.str[:600]
            chunks.append(d)
            rows.clear()
        if lots:
            lchunks.append(pd.DataFrame(lots))
            lots.clear()

    with open(tgz, "rb") as fh:
        for data in xml_members(fh):
            try:
                row, ls = parse_xml(data)
            except Exception:  # noqa: BLE001
                bad += 1
                continue
            if row and row["form_type"] != "change":
                rows.append(row)
                lots.extend(ls)
            if len(rows) >= 10000:
                flush()
    flush()
    df = pd.concat(chunks, ignore_index=True) if chunks else pd.DataFrame()
    lots = []
    if df.empty:
        df = pd.DataFrame(columns=["pub_no", *DATES])
    for c in DATES:
        df[c] = pd.to_datetime(df[c], errors="coerce")
    ldf = pd.concat(lchunks, ignore_index=True) if lchunks else pd.DataFrame()
    for c in LOT_DATES:
        if c in ldf:
            ldf[c] = pd.to_datetime(ldf[c], errors="coerce")
    os.makedirs(OUTD, exist_ok=True)
    ldf.to_parquet(os.path.join(OUTD, f"{pre}lots_{month}.parquet"), index=False, compression="zstd")
    df.to_parquet(out_n + ".tmp", index=False, compression="zstd")
    os.replace(out_n + ".tmp", out_n)
    if os.environ.get("KEEP_PKG") != "1":
        os.remove(tgz)
    return f"done {month}: {len(df)} eForms notices, {len(ldf)} lots, {bad} unparsable"


def months_between(a: str, b: str):
    y, m = map(int, a.split("-"))
    y2, m2 = map(int, b.split("-"))
    while (y, m) <= (y2, m2):
        yield f"{y:04d}-{m:02d}"
        m += 1
        if m == 13:
            y, m = y + 1, 1


def month_from_daily(month: str, first: int, last: int) -> str:
    """For the current month (no monthly package yet): stitch daily OJ S issues together."""
    os.makedirs(PKG, exist_ok=True)
    tgz = os.path.join(PKG, f"{month}.tar.gz")
    import tarfile as _tf
    with _tf.open(tgz + ".tmp", "w:gz") as out:
        for i in range(first, last + 1):
            url = f"https://ted.europa.eu/packages/daily/{month[:4]}{i:05d}"
            r = requests.get(url, timeout=300)
            if r.status_code != 200:
                print(f"skip issue {i}: {r.status_code}", flush=True)
                continue
            ti = _tf.TarInfo(f"{i:05d}.tar.gz")
            ti.size = len(r.content)
            out.addfile(ti, io.BytesIO(r.content))
    os.replace(tgz + ".tmp", tgz)
    return month_file(month)


def main():
    if sys.argv[1] == "daily":
        print(month_from_daily(sys.argv[2], int(sys.argv[3]), int(sys.argv[4])), flush=True)
        return
    a, b = sys.argv[1], sys.argv[2]
    w = int(sys.argv[3]) if len(sys.argv) > 3 else 4
    ms = list(months_between(a, b))[::-1]
    t0 = time.time()
    with ProcessPoolExecutor(w) as ex:
        futs = {ex.submit(month_file, m): m for m in ms}
        for fu in as_completed(futs):
            try:
                msg = fu.result()
            except Exception as e:  # noqa: BLE001
                msg = f"FAIL {futs[fu]}: {e!r}"
            print(f"[{time.time() - t0:.0f}s] {msg}", flush=True)


if __name__ == "__main__":
    main()
