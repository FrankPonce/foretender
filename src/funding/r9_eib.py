"""R9: EIB financing as an early signal of a buyer's tenders.

Idea. A public buyer that asks the European Investment Bank for a loan has a capital project: a hospital, a
tram line, a wastewater plant. The EIB publishes a summary sheet (promoter, cost, what will be built) months
before the promoter procures it, and EIB-financed contracts above the EU thresholds must be tendered on TED.
So: EIB sheet released on date X  ->  expect promoter P to publish calls in the CPV divisions the project
needs within 24 months.

Everything is explicit:
  * signal date   the sheet's release date on eib.org (scraped by eib_fetch.py)
  * buyer         promoter name == TED buyer name after normalisation and legal-form stripping, same country.
                  No fuzzy matching; every match is written out with its type.
  * object        CPV divisions from a fixed keyword table over the EIB title + description (KEYWORDS below)
  * window        (release date, release date + 24 months]
  * hit           a competition notice by the buyer in one of those divisions inside the window
  * named hit     ...whose title also contains a distinctive word of the EIB project title
                  (e.g. "HospitaCité"), i.e. the tender is visibly for this project
  * controls      (a) the buyer's own 24 months BEFORE the release (self-controlled, same buyer and divisions)
                  (b) timing null: a 24-month window placed at random in the buyer's observed history
                  (c) PIN check: did a PIN / market consultation precede the hit?

    python src/funding/r9_eib.py            # writes data/out/r9_*.csv and data/out/r9_cases.md
"""
from __future__ import annotations

import json
import os
import re
import sys
import unicodedata
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
EIB = ROOT / "data" / "eib"
NOTICES = Path(os.environ.get("NOTICES", ROOT / "data" / "ted" / "notices.parquet"))
OUT = Path(os.environ.get("R9_OUT", ROOT / "data" / "out"))
WINDOW_M = 24
# fixed before any outcome was looked at; calibration = releases up to CAL_END, test = after
CAL_END = pd.Timestamp(os.environ.get("R9_CAL_END", "2022-12-31"))

ISO3 = {"Austria": "AUT", "Belgium": "BEL", "Bulgaria": "BGR", "Croatia": "HRV", "Cyprus": "CYP",
        "Czechia": "CZE", "Czech Republic": "CZE", "Denmark": "DNK", "Estonia": "EST", "Finland": "FIN",
        "France": "FRA", "Germany": "DEU", "Greece": "GRC", "Hungary": "HUN", "Ireland": "IRL", "Italy": "ITA",
        "Latvia": "LVA", "Lithuania": "LTU", "Luxembourg": "LUX", "Malta": "MLT", "The Netherlands": "NLD",
        "Netherlands": "NLD", "Poland": "POL", "Portugal": "PRT", "Romania": "ROU", "Slovakia": "SVK",
        "Slovenia": "SVN", "Spain": "ESP", "Sweden": "SWE", "Norway": "NOR", "Iceland": "ISL",
        "Liechtenstein": "LIE"}

# keyword (regex on lower-case EIB title + description)  ->  CPV divisions the project will need.
# Fixed before looking at any outcome. 45 = construction works, 71 = architecture/engineering services.
KEYWORDS = [
    (r"\b(construct|build|extension|rehabilitat|refurbish|renovat|upgrad|modernis|reconstruct|retrofit)", ["45", "71"]),
    (r"\b(hospital|clinic|health ?care|medical|patient|imaging)", ["33", "45"]),
    (r"\b(school|university|campus|education|student|kindergarten|librar)", ["39", "45", "30"]),
    (r"\b(ict|digital|software|data cent|broadband|fibre|fiber|it infrastructure|cyber)", ["48", "72", "32", "30"]),
    (r"\b(rolling stock|train|tram|metro|bus(es)?|vehicle|fleet|locomotive|ferr(y|ies)|vessel)", ["34"]),
    (r"\b(railway|rail line|road|motorway|highway|bridge|tunnel|bypass|cycle|port|airport|runway)", ["45", "71"]),
    (r"\b(water supply|drinking water|wastewater|waste water|sewer|sewage|sanitation|desalination|flood)", ["45", "44", "42", "90"]),
    (r"\b(waste|recycling|incinerat|landfill|composting)", ["90", "42", "45"]),
    (r"\b(grid|electricity network|substation|transmission|distribution network|smart meter)", ["31", "45", "38"]),
    (r"\b(solar|photovoltaic|wind|heat pump|district heating|geothermal|biomass|energy efficien|street ?light)", ["09", "31", "45", "42"]),
    (r"\b(housing|dwelling|apartment|social rent)", ["45", "71"]),
    (r"\b(research|laborator|innovation centre|scientific)", ["38", "33", "45"]),
]

LEGAL = set("""sa spa s p a srl s r l sas sasu sarl gmbh ag kg aoer aor eg ev e v as a s asa oy oyj ab nv bv n v b v
plc ltd limited dd d d doo d o o sp z o o zoo spolka akcyjna a s s r o sro kft zrt nyrt ehf hf se sae slu sl s l
scarl scrl soc coop cooperativa ente epe e p e ip i p ipe s c i sci sem ltda ou oue as ad ood jsc uab ab""".split())
GENERIC = set("""project projects programme program framework loan loans phase investment investments plan
municipal municipality city region regional county national infrastructure infrastructures modernisation
modernization extension upgrade construction development rehabilitation new expansion network networks
energy water social public sector services service facility facilities ii iii iv mff the and for of de du
des la le les del della di da und der die das city's eib green climate sustainable urban rural
hospital hospitals university universities school schools college campus building buildings centre center
water wastewater waste drinking supply sewer sewage treatment plant plants road roads railway railways rail
metro tram trams station stations airport port ports bridge bridges tunnel motorway highway housing homes
health healthcare medical care clinical education research science innovation digital broadband fibre
electricity power solar wind offshore onshore storage heating district efficiency renewable renewables
transport mobility fleet buses vehicles rolling stock trains line lines corridor upgrading improvement
improvements replacement capacity reinforcement resilience smart connectivity distribution transmission
grid grids works equipment schemes scheme state government ministry agency authority company group holding
international european union fund funding finance financing facility credit line global part first second
third fourth fifth tranche midcap midcaps sharing priorities multi sustainability rollout digitalisation
digitalization manufacturing repowereu biotech covid covid19 recovery objective objectives action actions
smes enhanced support guarantee leasing bank banking capital equity venture
austria austrian belgium belgian bulgaria bulgarian croatia croatian cyprus cypriot czech czechia denmark
danish estonia estonian finland finnish france french germany german greece greek hungary hungarian ireland
irish italy italian latvia latvian lithuania lithuanian luxembourg malta maltese netherlands dutch poland
polish portugal portuguese romania romanian slovakia slovak slovenia slovenian spain spanish sweden swedish
norway norwegian iceland icelandic europe
roulant materiel climat logement logements urbains urbain energetique renovation reseau reseaux collectivites
territoriales hopital hospitalier sante eau assainissement ferroviaire routier lycees colleges ecoles
nahverkehr wohnen wohnungsbau programm nachhaltiges nachhaltige versorgungsinfrastruktur infrastruktur
klinikum krankenhaus schulen stadtwerke energie wasser abwasser schiene strassen
idrico settore regione ospedale ospedali scuole sanita ferroviario rete reti edilizia
hospital hospitales sanidad agua saneamiento ferrocarril carreteras vivienda viviendas
szpital kolej wodociagi""".split())


def norm(s):
    if not isinstance(s, str):
        return ""
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


def strip_legal(n):
    toks = n.split()
    while toks and toks[-1] in LEGAL:
        toks.pop()
    while toks and toks[0] in LEGAL:
        toks.pop(0)
    return " ".join(toks)


def divisions(text):
    t = (text or "").lower()
    out, why = [], []
    for pat, divs in KEYWORDS:
        m = re.search(pat, t)
        if m:
            why.append(m.group(0))
            out += [d for d in divs if d not in out]
    return out, why


# ordinary English words (lower-case entries of the system word list) are never project names
_DICT = Path("/usr/share/dict/words")
COMMON = {w.strip() for w in open(_DICT)} if _DICT.exists() else set()
COMMON = {w for w in COMMON if w and w[0].islower()}


def name_words(title, promoter):
    """Distinctive words of the EIB project title: >= 5 letters, not generic, not an ordinary English word
    (or its plural), not part of the promoter name. What survives is mostly proper nouns: HospitaCite, Paromlin."""
    pw = set(norm(promoter).split())
    return sorted({w for w in norm(title).split()
                   if len(w) >= 5 and w not in GENERIC and w not in pw and not any(ch.isdigit() for ch in w)
                   and w not in COMMON and w.rstrip("s") not in COMMON and w[:-2] not in COMMON})


def load_signals():
    proj = {json.loads(l)["id"]: json.loads(l) for l in open(EIB / "projects.jsonl")}
    rows = []
    for l in open(EIB / "sheets.jsonl"):
        r = json.loads(l)
        if "error" in r or not r.get("release_date") or not r.get("promoter"):
            continue
        p = proj[r["id"]]
        cs = [ISO3[c] for c in p["countries"] if c in ISO3]
        if len(cs) != 1:  # multi-country programmes cannot be pinned to one buyer
            continue
        d = re.search(r"Description\n(.*?)\n(Objectives|Environmental aspects|Procurement)\n", r["text"], re.S)
        desc = (d.group(1) if d else "") + " " + (p.get("description") or "")
        divs, why = divisions(p["title"] + " " + desc)
        rows.append({
            "eib_id": r["id"], "title": p["title"], "promoter": r["promoter"], "country": cs[0],
            "release_date": pd.to_datetime(r["release_date"], format="%d %B %Y", errors="coerce"),
            "status": p["status"], "status_date": pd.to_datetime(p["status_date"], format="%d/%m/%Y", errors="coerce"),
            "eib_finance": p["total_cost"], "sectors": "; ".join(p["sectors"]),
            "divisions": divs, "keywords": why, "name_words": name_words(p["title"], r["promoter"]),
            "description": desc.strip()[:600],
            # the sheet itself says the promoter will publish tender notices in the EU Official Journal (= TED)
            "ojeu_stated": bool(re.search(r"Official Journal|OJEU|\bTED\b", r["text"])),
        })
    s = pd.DataFrame(rows).dropna(subset=["release_date"])
    s["pnorm"] = s.promoter.map(norm)
    s["pkey"] = s.pnorm.map(strip_legal)
    return s


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    s = load_signals()
    print(f"EIB sheets usable: {len(s):,}; with CPV divisions: {(s.divisions.str.len() > 0).sum():,}")
    con = duckdb.connect()
    con.execute(f"SET memory_limit='{os.environ.get('DUCK_MEM', '6GB')}'")
    con.execute(f"""CREATE TABLE n AS SELECT pub_no, pub_date, buyer_key, buyer_name, buyer_country,
                      form_type, procedure_id, title, cpvs FROM read_parquet('{NOTICES}')""")
    data_start, data_end = con.execute("SELECT min(pub_date), max(pub_date) FROM n").fetchone()
    data_start, data_end = pd.Timestamp(data_start), pd.Timestamp(data_end)
    print("TED:", data_start.date(), "to", data_end.date())

    # ---- promoter -> buyer_key (exact normalised name, same country) -------------------------------
    names = con.execute("SELECT buyer_country, buyer_key, buyer_name, count(*) n FROM n "
                        "WHERE buyer_key IS NOT NULL AND buyer_name IS NOT NULL GROUP BY ALL").df()
    names["bnorm"] = names.buyer_name.map(norm)
    names["bkey"] = names.bnorm.map(strip_legal)
    m1 = s.merge(names, left_on=["country", "pnorm"], right_on=["buyer_country", "bnorm"])
    m1["match"] = "exact"
    m2 = s.merge(names, left_on=["country", "pkey"], right_on=["buyer_country", "bkey"])
    m2 = m2[m2.pkey.str.len() >= 6]
    m2["match"] = "legal-form stripped"
    m = pd.concat([m1, m2]).drop_duplicates(["eib_id", "buyer_key"])
    # keep buyer keys that carry the name; an ambiguous name (> 5 keys) is dropped
    nk = m.groupby("eib_id").buyer_key.nunique()
    m = m[m.eib_id.isin(nk[nk <= 5].index)]
    m[["eib_id", "promoter", "country", "buyer_key", "buyer_name", "n", "match"]].to_csv(OUT / "r9_matches.csv", index=False)
    print(f"promoters matched to TED buyers: {m.eib_id.nunique():,} sheets, {m.buyer_key.nunique():,} buyer keys")

    sig = m.groupby("eib_id").agg(buyer_keys=("buyer_key", lambda x: sorted(set(x))),
                                  buyer_name=("buyer_name", "first"), match=("match", "first")).reset_index()
    sig = s.merge(sig, on="eib_id")
    sig = sig[sig.divisions.str.len() > 0].copy()

    # ---- competition calls of matched buyers, by CPV division ---------------------------------------
    keys = sorted({k for ks in sig.buyer_keys for k in ks})
    con.register("keys", pd.DataFrame({"buyer_key": keys}))
    calls = con.execute("""
        SELECT DISTINCT n.pub_no, n.pub_date, n.buyer_key, n.form_type, n.title, substr(c, 1, 2) AS div
        FROM n JOIN keys USING (buyer_key), unnest(n.cpvs) AS t(c)
        WHERE n.form_type IN ('competition', 'planning', 'consultation') AND c IS NOT NULL""").df()
    calls["pub_date"] = pd.to_datetime(calls.pub_date)
    calls["tnorm"] = calls.title.map(norm)
    comp = calls[calls.form_type == "competition"]
    plan = calls[calls.form_type != "competition"]
    by = {k: g for k, g in comp.groupby("buyer_key")}
    pby = {k: g for k, g in plan.groupby("buyer_key")}

    W = pd.DateOffset(months=WINDOW_M)
    out = []
    for r in sig.itertuples():
        ks = [k for k in r.buyer_keys if k in by]
        gall = pd.concat([by[k] for k in ks]) if ks else comp.iloc[:0]
        exp_pubs = set(gall.loc[gall["div"].isin(r.divisions), "pub_no"])
        gall = gall.drop_duplicates("pub_no")              # one row per notice
        g = gall[gall.pub_no.isin(exp_pubs)]                # calls in the divisions the project needs
        oth = gall[~gall.pub_no.isin(exp_pubs)]             # the buyer's other calls: trend control
        x = r.release_date

        def aft(df):
            return df[(df.pub_date > x) & (df.pub_date <= x + W)].sort_values("pub_date")

        def bef(df):
            return df[(df.pub_date <= x) & (df.pub_date > x - W)].sort_values("pub_date")

        nw = r.name_words

        def named(df):
            if not nw or df.empty:
                return df.iloc[:0]
            return df[df.tnorm.map(lambda t: any(re.search(rf"\b{w}\b", t) for w in nw))]
        after, before = aft(g), bef(g)
        na, nb = named(aft(gall)), named(bef(gall))         # named calls: any division
        # timing null: share of 24-month windows, placed anywhere in the observable history, holding a call
        lo, hi = data_start, data_end - W
        null = np.nan
        if hi > lo:
            null = 0.0
            if len(g):
                starts = pd.date_range(lo, hi, freq="7D")
                d = np.sort(g.pub_date.values)
                i0 = np.searchsorted(d, starts.values, side="right")
                i1 = np.searchsorted(d, (starts + W).values, side="right")
                null = float(np.mean(i1 > i0))
        pk = [k for k in r.buyer_keys if k in pby]
        pl = pd.concat([pby[k] for k in pk]).drop_duplicates("pub_no") if pk else plan.iloc[:0]
        hit_pub = after.iloc[0] if len(after) else None
        pin = None
        if hit_pub is not None:
            pe = pl[pl.pub_no.isin(set(plan.loc[plan["div"].isin(r.divisions), "pub_no"]))]
            pe = pe[(pe.pub_date < hit_pub.pub_date) & (pe.pub_date >= hit_pub.pub_date - pd.DateOffset(years=2))]
            pin = pe.pub_date.min() if len(pe) else None
        nhit = na.iloc[0] if len(na) else None
        npin = None
        if nhit is not None:   # a PIN / consultation by this buyer that names the project, before the named call
            pn = named(pl[(pl.pub_date < nhit.pub_date) & (pl.pub_date >= nhit.pub_date - pd.DateOffset(years=2))])
            npin = pn.pub_date.min() if len(pn) else None
        out.append({
            "eib_id": r.eib_id, "title": r.title, "promoter": r.promoter, "buyer_name": r.buyer_name,
            "country": r.country, "release_date": x, "status": r.status, "eib_finance": r.eib_finance,
            "divisions": ",".join(r.divisions), "keywords": ",".join(r.keywords), "name_words": ",".join(nw),
            "match": r.match, "ojeu_stated": r.ojeu_stated, "split": "calibration" if x <= CAL_END else "test",
            "observable": (x - W >= data_start) and (x + W <= data_end),
            "before_observable": x - W >= data_start,
            "calls_before": len(before), "calls_after": len(after),
            "other_before": len(bef(oth)), "other_after": len(aft(oth)),
            "hit": len(after) > 0,
            "first_hit_pub_no": None if hit_pub is None else hit_pub.pub_no,
            "first_hit_date": None if hit_pub is None else hit_pub.pub_date,
            "first_hit_title": None if hit_pub is None else hit_pub.title,
            "pin_before_hit": pin is not None, "null_rate": null,
            "named_before": len(nb), "named_after": len(na), "named_hit": len(na) > 0,
            "named_pub_no": None if nhit is None else nhit.pub_no,
            "named_date": None if nhit is None else nhit.pub_date,
            "named_title": None if nhit is None else nhit.title,
            "named_pin_before": npin is not None, "named_pin_date": npin,
            "named_all_before": "; ".join(f"{a.pub_no} {a.pub_date.date()} {a.title}" for a in nb.head(5).itertuples()),
            "named_all_after": "; ".join(f"{a.pub_no} {a.pub_date.date()} {a.title}" for a in na.head(5).itertuples()),
            "description": r.description,
        })
    R = pd.DataFrame(out)
    R.to_csv(OUT / "r9_scored.csv", index=False)
    O = R[R.observable]
    print(f"\nscored signals: {len(R):,}, observable (24 m both sides inside TED data): {len(O):,}")
    rows = {}
    for name, X in [("calibration", O[O.split == "calibration"]), ("test", O[O.split == "test"]), ("all", O),
                    ("all, sheet states OJEU tendering", O[O.ojeu_stated])]:
        if X.empty:
            continue
        N = X[X.name_words.str.len() > 0]
        anyn = N[(N.named_before + N.named_after) > 0]
        rows[name] = {
            # headline: the tender names the project
            "signals": len(X), "signals_with_project_words": len(N),
            "named_hit_rate (call naming the project in 24 m after)": N.named_hit.mean(),
            "named_before_rate (same, 24 m before: control)": (N.named_before > 0).mean(),
            "named_calls_after": N.named_after.sum(), "named_calls_before": N.named_before.sum(),
            "named_after/before, trend-adjusted (all calls of the buyer)":
                (N.named_after.sum() / max(N.named_before.sum(), 1))
                / ((N.calls_after.sum() + N.other_after.sum()) / max(N.calls_before.sum() + N.other_before.sum(), 1)),
            "projects with any named call in +-24 m": len(anyn),
            "  ...share where EIB sheet came AFTER the first named call (late)": (anyn.named_before > 0).mean() if len(anyn) else np.nan,
            "named hits with no PIN naming the project": int((N.named_hit & ~N.named_pin_before).sum()),
            "median named lead (days)": (pd.to_datetime(N.named_date) - N.release_date).dt.days.median(),
            # footnote: division-level
            "division hit rate": X.hit.mean(), "division timing null": X.null_rate.mean(),
            "division lift vs null": X.hit.mean() / X.null_rate.mean(),
            "division after/before": X.calls_after.sum() / max(X.calls_before.sum(), 1),
            "other-division after/before (trend)": X.other_after.sum() / max(X.other_before.sum(), 1),
            "division diff-in-diff ratio": (X.calls_after.sum() / max(X.calls_before.sum(), 1))
                / (X.other_after.sum() / max(X.other_before.sum(), 1)),
            "division hits with no PIN (share)": (X.hit & ~X.pin_before_hit).sum() / max(X.hit.sum(), 1),
        }
    summary = pd.DataFrame(rows)
    summary.to_csv(OUT / "r9_summary.csv")
    pd.set_option("display.width", 200)
    print(summary.to_string(float_format=lambda v: f"{v:,.3f}"))
    cases(R)


def cases(R, n=12):
    """Named hits: the tender title names the EIB project. Prefer no PIN, longer lead, bigger projects."""
    c = R[R.named_hit & R.before_observable & (R.named_before == 0)].copy()
    c["lead"] = (pd.to_datetime(c.named_date) - c.release_date).dt.days
    c = c.sort_values(["named_pin_before", "eib_finance"], ascending=[True, False])
    c.to_csv(OUT / "r9_case_candidates.csv", index=False)
    c = c.head(n)
    L = ["# R9 proof cases: EIB summary sheet first, TED call later\n",
         "Named hit = the TED call title contains a distinctive word of the EIB project title, published after the",
         "sheet's release date, and the buyer published no call naming it in the 24 months before.\n"]
    for r in c.itertuples():
        L += [f"## {r.title} ({r.country})", "",
              f"* Evidence: EIB summary sheet [{r.eib_id}](https://www.eib.org/en/projects/all/{r.eib_id}), "
              f"released {r.release_date.date()}, promoter {r.promoter}, proposed EIB finance {r.eib_finance:,.0f} EUR",
              f"* Rule: R9, keywords {r.keywords} -> CPV divisions {r.divisions}; project words {r.name_words}",
              f"* Buyer on TED: {r.buyer_name} (match: {r.match})",
              f"* Call: [{r.named_pub_no}](https://ted.europa.eu/en/notice/-/detail/{r.named_pub_no}), "
              f"{pd.Timestamp(r.named_date).date()}, \"{r.named_title}\"",
              f"* Lead: {r.lead} days after the sheet ({r.split} split). PIN or consultation naming the project before the call: "
              f"{'yes, ' + str(pd.Timestamp(r.named_pin_date).date()) if r.named_pin_before else 'no'}",
              f"* Other named calls: {r.named_all_after}", ""]
    (OUT / "r9_cases.md").write_text("\n".join(L))


if __name__ == "__main__":
    sys.exit(main())
