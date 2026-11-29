"""Parse pre-eForms TED XML (TED_EXPORT, schema R2.0.9) into the same notice/lot columns.

Why: 4-year frameworks that expire in 2026 were awarded in 2021-2022, before eForms.
R2.0.9 award notices (F03/F06/F25) rarely carry the duration; the call (F02/F05/F24) does, and the
award points to it in PROCEDURE/NOTICE_NUMBER_OJ. We synthesise procedure_id = "R2:<call pub_no>"
on both so contract_ends() joins them exactly like eForms ContractFolderIDs.
"""
from __future__ import annotations

import re

import pycountry
from lxml import etree

from build_tables import UNIT_MONTHS, norm_id, norm_name

NS = "{http://publications.europa.eu/resource/schema/ted/R2.0.9/publication}"
FORM_MAP = {
    "F01": "planning", "F04": "planning", "F02": "competition", "F05": "competition", "F07": "competition",
    "F12": "competition", "F24": "competition", "F03": "result", "F06": "result", "F13": "result",
    "F25": "result", "F15": "dir-awa-pre", "F20": "cont-modif", "F14": "change", "F08": "buyer-profile",
}
PT = {"PT_OPEN": "open", "PT_RESTRICTED": "restricted", "PT_COMPETITIVE_NEGOTIATION": "neg-w-call",
      "PT_NEGOTIATED_WITH_PRIOR_CALL": "neg-w-call", "PT_COMPETITIVE_DIALOGUE": "comp-dial",
      "PT_INNOVATION_PARTNERSHIP": "innovation", "PT_AWARD_CONTRACT_WITHOUT_CALL": "neg-wo-call",
      "PT_NEGOTIATED_WITHOUT_PUBLICATION": "neg-wo-call", "PT_AWARD_CONTRACT_WITHOUT_PUBLICATION": "neg-wo-call",
      "PT_INVOLVING_NEGOTIATION": "neg-w-call", "PT_AWARD_CONTRACT_WITH_PRIOR_PUBLICATION": "neg-w-call"}
_ISO3 = {}


def iso3(a2):
    if not a2:
        return None
    a2 = {"UK": "GB", "EL": "GR"}.get(a2, a2)
    if a2 not in _ISO3:
        c = pycountry.countries.get(alpha_2=a2)
        _ISO3[a2] = c.alpha_3 if c else a2
    return _ISO3[a2]


def _t(el, path):
    if el is None:
        return None
    return _text(el.find(_p(path)))


def _p(path):
    return "/".join(NS + seg if seg and not seg.startswith(".") else seg for seg in path.split("/"))


def _text(x):
    if x is None:
        return None
    s = " ".join(t.strip() for t in x.itertext() if t and t.strip())
    return s or None


def _all(el, path):
    return [] if el is None else el.findall(_p(path))


def ojs_to_pubno(s):
    """'2021/S 041-101567' -> '101567-2021'"""
    if not s:
        return None
    m = re.match(r"\s*(\d{4})/S\s*\d+-0*(\d+)", s)
    return f"{m.group(2)}-{m.group(1)}" if m else None


def d10(s):
    if not s:
        return None
    s = s.strip()
    if re.match(r"^\d{8}$", s):
        return f"{s[:4]}-{s[4:6]}-{s[6:]}"
    return s[:10] if re.match(r"^\d{4}-\d{2}-\d{2}", s) else None


def fnum(s):
    try:
        return float(str(s).replace(" ", "").replace(",", "."))
    except (TypeError, ValueError):
        return None


def parse_r2(root):
    global NS
    NS = "{" + (etree.QName(root).namespace or "") + "}"  # R2.0.9 variants: full URI or "ted/R2.0.9.S02/publication"
    doc_id = root.get("DOC_ID")
    cds = root.find(_p("CODED_DATA_SECTION"))
    pub_date = d10(_t(cds, "REF_OJS/DATE_PUB"))
    fs = root.find(_p("FORM_SECTION"))
    if fs is None or len(fs) == 0:
        return None, []
    form = next((f for f in fs if f.get("CATEGORY") == "ORIGINAL"), fs[0])
    fcode = form.get("FORM") or etree.QName(form).localname[:3]
    form_type = FORM_MAP.get(fcode)
    notice = form.find(_p("NOTICE"))
    ntype = notice.get("TYPE") if notice is not None else None
    if fcode in ("F21", "F22", "F23"):
        form_type = {"PRI_ONLY": "planning", "CONTRACT": "competition", "PRI_CALL_COMPETITION": "competition",
                     "AWARD_CONTRACT": "result", "QUALIFICATION_SYSTEM": "competition"}.get(ntype, "other")
    if fcode == "F01" and ntype in ("PRI_CALL_COMPETITION", "PRI_REDUCING_TIME_LIMITS"):
        form_type = "competition" if ntype == "PRI_CALL_COMPETITION" else "planning"
    if form_type is None or form_type in ("change", "buyer-profile"):
        return None, []

    cb = form.find(_p("CONTRACTING_BODY/ADDRESS_CONTRACTING_BODY"))
    name = _t(cb, "OFFICIALNAME")
    country = iso3(cb.find(_p("COUNTRY")).get("VALUE")) if cb is not None and cb.find(_p("COUNTRY")) is not None else None
    oid = norm_id(_t(cb, "NATIONALID"))
    nname = norm_name(name)
    buyer_key = f"{country}|id:{oid}" if oid else (f"{country}|nm:{nname}" if nname else None)
    nuts_el = cb.find("{*}NUTS") if cb is not None else None

    oc = form.find(_p("OBJECT_CONTRACT"))
    cpvs = []
    for c in _all(oc, "CPV_MAIN/CPV_CODE") + _all(oc, "OBJECT_DESCR/CPV_ADDITIONAL/CPV_CODE"):
        if c.get("CODE"):
            cpvs.append(c.get("CODE"))
    proc = form.find(_p("PROCEDURE"))
    ptype = None
    if proc is not None:
        for ch in proc:
            k = etree.QName(ch).localname
            if k in PT:
                ptype = PT[k]
                break
    framework = proc is not None and proc.find(_p("FRAMEWORK")) is not None
    dps = proc is not None and proc.find(_p("DPS")) is not None
    prev_cn = ojs_to_pubno(_t(proc, "NOTICE_NUMBER_OJ"))
    if form_type == "competition":
        procedure_id = f"R2:{doc_id}"
    elif prev_cn:
        procedure_id = f"R2:{prev_cn}"
    else:
        procedure_id = None

    lots = []
    for od in _all(oc, "OBJECT_DESCR"):
        L = {"lot_id": _t(od, "LOT_NO") or od.get("ITEM")}
        dur = od.find(_p("DURATION"))
        if dur is not None and dur.text:
            u = {"MONTH": "MONTH", "DAY": "DAY", "YEAR": "YEAR"}.get(dur.get("TYPE"), "MONTH")
            v = fnum(dur.text)
            L["duration_m"] = v * UNIT_MONTHS[u] if v is not None else None
        L["start"] = d10(_t(od, "DATE_START"))
        L["end"] = d10(_t(od, "DATE_END"))
        L["renewal_desc"] = _t(od, "RENEWAL_DESCR")
        L["max_renewals"] = 1.0 if od.find(_p("RENEWAL")) is not None else (0.0 if od.find(_p("NO_RENEWAL")) is not None else None)
        L["option_desc"] = _t(od, "OPTIONS_DESCR")
        L["lot_title"] = _t(od, "TITLE")
        L["lot_est_value"] = fnum(_t(od, "VAL_OBJECT"))
        L["eu_funds"] = od.find(_p("EU_PROGR_RELATED")) is not None
        L["lot_cpvs"] = [c.get("CODE") for c in _all(od, "CPV_ADDITIONAL/CPV_CODE") if c.get("CODE")]
        lots.append(L)

    # recurrence (Section VI.1) and PIN expected date
    ci = form.find(_p("COMPLEMENTARY_INFO"))
    recurrent = ci is not None and ci.find(_p("RECURRENT_PROCUREMENT")) is not None
    rec_desc = _t(ci, "ESTIMATED_TIMING")
    future = None
    for od in _all(oc, "OBJECT_DESCR"):
        future = future or d10(_t(od, "DATE_PUBLICATION_NOTICE"))
    future = future or d10(_t(oc, "DATE_PUBLICATION_NOTICE"))

    # awards
    winners, wids, wctry, bids, concl, results, total = [], [], [], [], [], [], None
    for ac in _all(form, "AWARD_CONTRACT"):
        lot_no = _t(ac, "LOT_NO")
        L = next((l for l in lots if l["lot_id"] == lot_no), None)
        if L is None:
            L = {"lot_id": lot_no or ac.get("ITEM")}
            lots.append(L)
        aw = ac.find(_p("AWARDED_CONTRACT"))
        if aw is None:
            nac = ac.find(_p("NO_AWARDED_CONTRACT"))
            L["result"] = "clos-nw" if nac is not None else None
            results.append(L["result"])
            continue
        L["result"] = "selec-w"
        results.append("selec-w")
        nb = fnum(_t(aw, "TENDERS/NB_TENDERS_RECEIVED"))
        L["bids"] = nb
        if nb is not None:
            bids.append(nb)
        L["conclusion"] = d10(_t(aw, "DATE_CONCLUSION_CONTRACT"))
        if L["conclusion"]:
            concl.append(L["conclusion"])
        ws = []
        for c in _all(aw, "CONTRACTORS/CONTRACTOR/ADDRESS_CONTRACTOR"):
            ws.append(_t(c, "OFFICIALNAME"))
            if _t(c, "NATIONALID"):
                wids.append(_t(c, "NATIONALID"))
            co = c.find(_p("COUNTRY"))
            if co is not None:
                wctry.append(iso3(co.get("VALUE")))
        L["winners"] = [w for w in ws if w]
        winners.extend(L["winners"])
        L["award_value"] = fnum(_t(aw, "VALUES/VAL_TOTAL"))
    total = fnum(_t(oc, "VAL_TOTAL"))

    mod_desc = mod_reason = None
    if fcode == "F20":
        mc = form.find(_p("MODIFICATIONS_CONTRACT"))
        mod_desc = _t(mc, "INFO_MODIFICATIONS/SHORT_DESCR")
        mod_reason = _t(mc, "INFO_MODIFICATIONS/ADDITIONAL_NEED") or _t(mc, "INFO_MODIFICATIONS/UNFORESEEN_CIRCUMSTANCE")
        dp = mc.find(_p("DESCRIPTION_PROCUREMENT")) if mc is not None else None
        if dp is not None:
            dur = dp.find(_p("DURATION"))
            L = {"lot_id": "MOD", "start": d10(_t(dp, "DATE_START")), "end": d10(_t(dp, "DATE_END"))}
            if dur is not None and dur.text and fnum(dur.text) is not None:
                L["duration_m"] = fnum(dur.text) * UNIT_MONTHS.get(dur.get("TYPE"), 1.0)
            lots.append(L)

    def agg(key, fn):
        v = [l[key] for l in lots if l.get(key) is not None]
        return fn(v) if v else None

    row = {
        "pub_no": doc_id, "form_type": form_type, "notice_type": f"R2-{fcode}" + (f"-{ntype}" if ntype else ""),
        "subtype": fcode, "pub_date": pub_date, "procedure_id": procedure_id, "procedure_type": ptype,
        "buyer_key": buyer_key, "buyer_name": name, "buyer_oid": oid, "buyer_country": country,
        "buyer_city": _t(cb, "TOWN"), "buyer_legal_type": None, "main_activity": None,
        "nuts": nuts_el.get("CODE") if nuts_el is not None else None,
        "title": _t(oc, "TITLE"), "title_lang": form.get("LG"),
        "description": (_t(oc, "SHORT_DESCR") or "")[:3000] or None,
        "cpv_main": cpvs[0] if cpvs else None, "cpvs": list(dict.fromkeys(cpvs)), "n_lots": len(lots),
        "est_value": fnum(_t(oc, "VAL_ESTIMATED_TOTAL")), "est_cur": None, "total_value": total, "total_cur": None,
        "duration_m_max": agg("duration_m", max), "start_min": agg("start", min), "end_max": agg("end", max),
        "max_renewals": agg("max_renewals", max),
        "renewal_desc": next((l["renewal_desc"] for l in lots if l.get("renewal_desc")), None),
        "option_desc": next((l["option_desc"] for l in lots if l.get("option_desc")), None),
        "recurrent": recurrent, "recurrence_desc": rec_desc, "future_notice": future,
        "framework": framework, "framework_kind": "fa-r2" if framework else None, "dps": dps,
        "eu_funds": any(l.get("eu_funds") for l in lots),
        "bids_min": min(bids) if bids else None, "bids_max": max(bids) if bids else None,
        "n_lot_results": len(results), "n_lot_won": sum(r == "selec-w" for r in results),
        "n_lot_closed_nw": sum(r == "clos-nw" for r in results), "n_lot_open_nw": 0,
        "winners": list(dict.fromkeys(winners))[:20], "winner_ids": list(dict.fromkeys(wids))[:20],
        "winner_countries": list(dict.fromkeys(c for c in wctry if c)), "winner_sizes": [],
        "conclusion_min": min(concl) if concl else None, "deadline_min": d10(_t(proc, "DATE_RECEIPT_TENDERS")),
        "links": [x for x in [prev_cn] if x], "modification_desc": mod_desc, "modification_reason": mod_reason,
        "relaunch": False,
    }
    for l in lots:
        l["pub_no"] = doc_id
    return row, lots
