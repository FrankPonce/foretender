"""R10: "Who is being paid to write the next tender?"

A buyer that tenders for procurement consultancy (CPV 79418000: someone to prepare specifications, tender
documents and evaluation for a named project) is about to tender that project. The consultancy call is public on
date X; the project tender comes later. Test: does a competition notice naming the project appear in the buyer's
country in the 24 months after X more often than in the 24 months before?

Explicit rules:
  * signal         contract notice (cn-standard) with CPV 79418000, eForms era (from 2023-10-25, when TED
                   notices started carrying the buyer's own title), up to 24 months before the data end
  * project words  words of the buyer's title, >= 5 letters, not generic, not consultancy vocabulary, not an
                   ordinary English word, not part of the buyer's name (what survives is mostly proper nouns)
  * abstain        if the words hit more than MAX_HITS notices in the 48 months: a place or common word
  * outcome        first competition notice naming the project after X (named hit), not itself a procurement
                   consultancy call; control: the same in the 24 months before X
  * same buyer     stricter variant: the named notice's buyer shares a name word with the signal's buyer

    python src/prep/r10_prep.py fetch     # -> data/out/r10_signals.jsonl
    python src/prep/r10_prep.py query     # -> data/out/r10_prep.jsonl (resumable)
    python src/prep/r10_prep.py summary   # -> data/out/r10_scored.csv, r10_summary.csv
"""
import json
import os
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src" / "funding"))
import r9_eib  # noqa: E402  (norm, GENERIC, COMMON)

OUT = Path(os.environ.get("R10_OUT", ROOT / "data" / "out"))
API = "https://api.ted.europa.eu/v3/notices/search"
MAX_HITS = 30
SIG_START, DATA_END = pd.Timestamp("2023-10-25"), pd.Timestamp("2026-11-27")
W = pd.DateOffset(months=24)
SIG_END = DATA_END - W
CAL_END = pd.Timestamp("2024-04-30")  # calibration: signals up to Apr 2024; test: May-Nov 2024
COMPETITION = {"cn-standard", "cn-social", "cn-desg", "subco", "qu-sy"}
PLANNING = {"pin-only", "pin-buyer", "pin-rtl", "pin-cfc-standard", "pin-cfc-social", "pin-tran", "pmc"}

# consultancy / tendering vocabulary in the main EU languages: it names the advice, not the project
PREP = set(r9_eib.norm("""
procurement procurements consultancy consultant consultants consulting advisory adviser advisor services service
support assistance tender tenders tendering documents documentation preparation technical commercial financial
legal specialist specialists expert experts expertise management manager project projects owner client
upphandling upphandlingar upphandlingsstod upphandlingskonsult konsult konsulter konsulttjanster tjanster stod
radgivning ramavtal kommun region beratung beratungsleistungen vergabe vergabeverfahren vergabeberatung
ausschreibung ausschreibungen unterstutzung begleitung durchfuhrung leistungen rahmenvertrag projektsteuerung
maitrise ouvrage conseil accompagnement marche marches passation consultation juridique mission missions
prestations prestation assistant aanbesteding aanbestedingen begeleiding advies ondersteuning inkoop
hankinta hankinnat hankintakonsultointi hankintapalvelut asiantuntija asiantuntijapalvelut palvelut konsultointi
doradztwo przetargowe zamowienia zamowien uslugi uslug przygotowanie consulenza supporto servizi servizio gara
gare appalto appalti affidamento asesoramiento licitacion licitaciones contratacion apoyo servicios asistencia
assistencia tecnica tecnico juridica servicos contratacao consultoria aquisicao poradenstvi zakazky verejne
sluzby podpora sluzieb verejnych zakazek tanacsadas kozbeszerzesi szolgaltatas consultanta achizitii servicii
achizitiilor publice savjetovanje nabava usluge svetovanje javnih narocil naročil storitve
objektplanung tragwerksplanung technische technischen ausrustung gebaude gebauden gebaudeplanung freianlagen
planungsleistungen planung planungen leistungsphasen leistungsphase generalplanung generalplaner fachplanung
fachplanungen ingenieurleistungen ingenieurbauwerke ingenieurbauwerk architektenleistungen architektur
architekten neubau neubaus erweiterung erweiterungsbau sanierung generalsanierung umbau ersatzneubau errichtung
anlagengruppen anlagengruppe elektrotechnik heizung luftung sanitar brandschutz bauphysik verkehrsanlagen
verhandlungsverfahren teilnahmewettbewerb stadt landkreis gemeinde markt kreis landeshauptstadt hansestadt
bauvorhaben baumassnahme massnahme vorhaben stufenweise beauftragung leistungen bauleitung projektsteuerung
einer eines entwicklung umsetzung erstellung vorbereitung anlage anlagen standort abschnitt abteilung einrichtung
bereich objekt instandsetzung neuerrichtung wiederherstellung planungs honorarleistungen gutachterleistungen
optionale fachplanungsleistungen objektplanungsleistung objektplanungsleistungen elektroplanung uberwachungsleistungen
bauuberwachungsleistungen innenraume leistg kommunikation projektmanagement wettbewerblicher dialog rahmenvertrag
achizitie asistenta publica tehnica pregatirea proiectului vederea modernizare usluge upravljanja projektom gradnje
grundschule realschule gymnasium schule sporthalle turnhalle kindertagesstatte verwaltungsgebaude feuerwehr
feuerwache rathaus klinikum krankenhaus hochschule universitat
""").split())
# how a signal group is selected: the notice itself says the contractor prepares the buyer's tender
SIGNALS = {
    "procurement consultancy (CPV 79418000)": "classification-cpv=79418000",
    "planner prepares the tender (HOAI phases 6-7)": '(FT~"Vorbereitung der Vergabe" OR FT~"Mitwirkung bei der Vergabe")',
    "preparation of tender (English text)": '(FT~"preparation of tender" OR FT~"tender preparation")',
}


def search(query, fields, limit=100, page=1, tries=6):
    body = json.dumps({"query": query, "limit": limit, "page": page, "fields": fields}).encode()
    for i in range(tries):
        try:
            req = urllib.request.Request(API, data=body, headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.loads(r.read())
        except Exception as e:  # noqa: BLE001
            if i == tries - 1:
                return {"error": repr(e)[:200]}
            time.sleep((15 if "429" in repr(e) else 4) * (i + 1))


def text(v):
    if isinstance(v, dict):
        for lang in ("eng", "fra", "deu", "spa", "ita", "swe", "nld"):
            if lang in v:
                x = v[lang]
                return x[0] if isinstance(x, list) else x
        x = next(iter(v.values()), None)
        return x[0] if isinstance(x, list) else x
    if isinstance(v, list):
        return v[0] if v else None
    return v


def words(title, buyer):
    bw = set(r9_eib.norm(buyer or "").split())
    return sorted({w for w in r9_eib.norm(title or "").split()
                   if len(w) >= 5 and w not in r9_eib.GENERIC and w not in PREP and w not in bw
                   and not any(ch.isdigit() for ch in w)
                   and w not in r9_eib.COMMON and w.rstrip("s") not in r9_eib.COMMON
                   and w[:-2] not in r9_eib.COMMON})


def fetch():
    OUT.mkdir(parents=True, exist_ok=True)
    F = ["publication-number", "publication-date", "notice-type", "notice-title", "buyer-name", "buyer-country",
         "classification-cpv"]
    rows, seen = [], set()
    for group, sq in SIGNALS.items():
        q = (f"{sq} AND notice-type=cn-standard AND publication-date>={SIG_START:%Y%m%d} "
             f"AND publication-date<={SIG_END:%Y%m%d}")
        page = 1
        while True:
            d = search(q, F, limit=250, page=page)
            ns = d.get("notices", [])
            for x in ns:
                if x["publication-number"] in seen:
                    continue
                seen.add(x["publication-number"])
                # eForms notice titles read "Country – CPV name – buyer's own title"
                nt = (x.get("notice-title") or {})
                nt = nt.get("eng") or text(nt) or ""
                title = nt.split(" – ", 2)[2] if nt.count(" – ") >= 2 else ""
                rows.append({"pub_no": x["publication-number"], "date": x["publication-date"][:10], "group": group,
                             "title": title, "buyer": text(x.get("buyer-name")),
                             "country": text(x.get("buyer-country")), "cpv": x.get("classification-cpv")})
            print(f"{group} page {page}: {len(ns)} (total {d.get('totalNoticeCount')})", flush=True)
            if len(ns) < 250:
                break
            page += 1
    with open(OUT / "r10_signals.jsonl", "w") as f:
        for r in rows:
            r["words"] = words(r["title"], r["buyer"])
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(len(rows), "signals,", sum(1 for r in rows if r["words"]), "with project words")


SEEN_COMMON = {}  # (word, country) -> hits; signal windows overlap by 35+ of 48 months, so a word with
                  # more than 2 x MAX_HITS in one window is treated as common in the others without a new query


def one(r):
    """One query per project word; a word with more than MAX_HITS notices in the 48 months is dropped
    (place or common word). The signal abstains if no word is distinctive."""
    x = pd.Timestamp(r["date"])
    kept, totals, notices, err = [], {}, {}, None
    for w in r["words"]:
        if SEEN_COMMON.get((w, r["country"]), 0) > 2 * MAX_HITS:
            totals[w] = SEEN_COMMON[(w, r["country"])]
            continue
        q = (f'FT~"{w}" AND buyer-country={r["country"]} AND publication-date>={(x - W):%Y%m%d} '
             f"AND publication-date<={(x + W):%Y%m%d} AND NOT classification-cpv=79418000")
        d = search(q, ["publication-number", "publication-date", "notice-type", "notice-title", "buyer-name",
                       "classification-cpv"], limit=MAX_HITS + 1)
        if d.get("error"):
            err = d["error"]
            continue
        totals[w] = d.get("totalNoticeCount")
        SEEN_COMMON[(w, r["country"])] = max(SEEN_COMMON.get((w, r["country"]), 0), totals[w] or 0)
        if totals[w] is not None and totals[w] <= MAX_HITS:
            kept.append(w)
            for n in d.get("notices", []):
                notices[n.get("publication-number")] = {
                    "pub_no": n.get("publication-number"), "date": (n.get("publication-date") or "")[:10],
                    "type": n.get("notice-type"), "title": text(n.get("notice-title")), "word": w,
                    "buyer": text(n.get("buyer-name")), "cpv": (n.get("classification-cpv") or [None])[0]}
    return {"pub_no": r["pub_no"], "kept": kept, "word_totals": totals, "error": err,
            "total": 0 if kept else MAX_HITS + 1, "notices": list(notices.values())}


def query():
    S = [json.loads(l) for l in open(OUT / "r10_signals.jsonl")]
    S = [r for r in S if r["words"] and r["country"]]
    path = OUT / "r10_prep.jsonl"
    done = {json.loads(l)["pub_no"] for l in open(path)} if path.exists() else set()
    by_no = {r["pub_no"]: r for r in S}
    for l in open(path) if path.exists() else []:
        rec = json.loads(l)
        c = by_no.get(rec["pub_no"], {}).get("country")
        for w, t in rec["word_totals"].items():
            SEEN_COMMON[(w, c)] = max(SEEN_COMMON.get((w, c), 0), t or 0)
    order = {g: i for i, g in enumerate(["planner prepares the tender (HOAI phases 6-7)",
                                         "procurement consultancy (CPV 79418000)",
                                         "preparation of tender (English text)"])}
    todo = sorted([r for r in S if r["pub_no"] not in done], key=lambda r: order[r["group"]])
    print(f"{len(S)} signals with words, {len(todo)} to query", flush=True)
    with open(path, "a") as f, ThreadPoolExecutor(8) as ex:
        for n, rec in enumerate(ex.map(one, todo), 1):
            if rec["error"]:  # rate-limited or failed: leave it for the next run instead of scoring it as abstain
                continue
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            f.flush()
            if n % 50 == 0:
                print(f"{n}/{len(todo)}", flush=True)


def downstream(cpv):
    """Works (CPV 45) or supplies (03-44, 48): the purchase the tender preparation is for. Services (50-98)
    include the project's other planning and consultancy lots, which are tendered alongside, not after."""
    try:
        d = int(str(cpv)[:2])
    except ValueError:
        return False
    return d <= 45 or d == 48


def sign_p(a, b):
    from math import comb
    n = a + b
    return round(sum(comb(n, k) for k in range(a, n + 1)) / 2 ** n, 3) if n else None


def summary():
    S = pd.DataFrame([json.loads(l) for l in open(OUT / "r10_signals.jsonl")])
    A = pd.DataFrame([json.loads(l) for l in open(OUT / "r10_prep.jsonl")]).merge(
        S[["pub_no", "date", "group", "title", "buyer", "country", "words"]], on="pub_no")
    rows = []
    for r in A.itertuples():
        if isinstance(r.error, str):
            continue
        x = pd.Timestamp(r.date)
        ns = pd.DataFrame(r.notices or [], columns=["pub_no", "date", "type", "title", "word", "buyer", "cpv"])
        ns["date"] = pd.to_datetime(ns.date)
        bw = set(r9_eib.norm(r.buyer or "").split()) - r9_eib.GENERIC
        ns["same_buyer"] = ns.buyer.fillna("").map(lambda b: len(bw & set(r9_eib.norm(b).split())) > 0)
        ns["downstream"] = ns.cpv.map(downstream)
        comp = ns[ns.type.isin(COMPETITION) & (ns.pub_no != r.pub_no)]
        plan = ns[ns.type.isin(PLANNING)]
        ca, cb = comp[comp.date > x].sort_values("date"), comp[comp.date < x]
        sa, sb = ca[ca["same_buyer"].astype(bool)], cb[cb["same_buyer"].astype(bool)]
        da, db = sa[sa["downstream"].astype(bool)], sb[sb["downstream"].astype(bool)]  # main outcome: same buyer, works/supplies, names the project
        first = da.iloc[0] if len(da) else None
        rows.append({"pub_no": r.pub_no, "date": x.date(), "title": r.title, "buyer": r.buyer, "country": r.country,
                     "group": r.group, "words": " ".join(r.kept), "split": "calibration" if x <= CAL_END else "test",
                     "status": "abstain" if r.total > MAX_HITS else "scored",
                     "named_before": len(cb), "named_after": len(ca),
                     "same_buyer_before": len(sb), "same_buyer_after": len(sa),
                     "works_before": len(db), "works_after": len(da),
                     "first_pub_no": None if first is None else first.pub_no,
                     "first_date": None if first is None else first.date.date(),
                     "first_days": None if first is None else (first.date - x).days,
                     "first_title": None if first is None else first.title,
                     "first_word": None if first is None else first.word,
                     "first_buyer": None if first is None else first.buyer,
                     "first_cpv": None if first is None else first.cpv,
                     "pin_before_first": bool(first is not None and (plan.date < first.date).any()),
                     "works_before_list": "; ".join(f"{a.pub_no} {a.date.date()} {a.title}" for a in db.head(3).itertuples())})
    T = pd.DataFrame(rows).sort_values("date")
    # one project often has several planner calls (building, structure, services): count it once, at its first call
    T["project"] = T.country + "|" + T.words.where(T.words != "", T.pub_no)
    T = T.drop_duplicates("project")
    T.to_csv(OUT / "r10_scored.csv", index=False)
    out = {}
    groups = [("calibration", T[T.split == "calibration"]), ("test", T[T.split == "test"]), ("all", T)]
    groups += [(g, T[T.group == g]) for g in SIGNALS]
    for name, X in groups:
        Y = X[X.status == "scored"]
        anyw = Y[(Y.works_before + Y.works_after) > 0]
        out[name] = {
            "signals queried": len(X), "abstained (no distinctive word)": int((X.status == "abstain").sum()),
            "scored": len(Y),
            "any named notice after (24 m)": round((Y.named_after > 0).mean(), 3),
            "any named notice before (24 m)": round((Y.named_before > 0).mean(), 3),
            "WORKS/SUPPLY tender, same buyer, after (24 m)": round((Y.works_after > 0).mean(), 3),
            "WORKS/SUPPLY tender, same buyer, before (control)": round((Y.works_before > 0).mean(), 3),
            "  only after (signal led)": int(((Y.works_after > 0) & (Y.works_before == 0)).sum()),
            "  only before (signal late)": int(((Y.works_before > 0) & (Y.works_after == 0)).sum()),
            "  both": int(((Y.works_before > 0) & (Y.works_after > 0)).sum()),
            "median days to first works/supply tender": Y.first_days.median(),
            "  with no PIN before it": int(((Y.works_after > 0) & ~Y.pin_before_first).sum()),
            "sign test p (led vs late, one-sided)": sign_p(int(((Y.works_after > 0) & (Y.works_before == 0)).sum()),
                                                           int(((Y.works_before > 0) & (Y.works_after == 0)).sum()))}
    R = pd.DataFrame(out)
    R.to_csv(OUT / "r10_summary.csv")
    print(R.to_string())
    C = T[(T.status == "scored") & (T.works_after > 0) & (T.works_before == 0)].sort_values("first_days", ascending=False)
    C.to_csv(OUT / "r10_cases.csv", index=False)
    print(f"\n{len(C)} case candidates -> r10_cases.csv")


if __name__ == "__main__":
    {"fetch": fetch, "query": query, "summary": summary}[sys.argv[1]]()
