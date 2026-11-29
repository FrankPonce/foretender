"""Precursor rules. Each one turns public notices into dated, evidenced predictions.

Every rule is a plain function: notices -> predictions DataFrame (harness.PRED_COLS).
The `evidence` string is what a sales rep would read: which notice, which field, which date.
"""
from __future__ import annotations

import re

import numpy as np
import pandas as pd

from harness import PRED_COLS

M = pd.DateOffset


def _url(pub_no):
    return f"https://ted.europa.eu/en/notice/-/detail/{pub_no}"


def _months(x):
    return pd.to_timedelta(np.round(x * 30.4375), unit="D")


# --------------------------------------------------------------------------- R0 baseline
def r0_pin(n: pd.DataFrame) -> pd.DataFrame:
    """BASELINE (what Viran already sees): a PIN / market consultation announces a call.
    Window: publication -> stated future-notice date + 3 months (or 12 months if none)."""
    p = n[n.form_type.isin(["planning", "consultation"])].copy()
    p["window_start"] = p.pub_date
    p["window_end"] = np.where(p.future_notice.notna(), p.future_notice + pd.Timedelta(days=91),
                               p.pub_date + pd.Timedelta(days=365))
    p["window_end"] = pd.to_datetime(p.window_end)
    p["rule"] = np.where(p.form_type == "consultation", "R0b_market_consultation", "R0a_PIN")
    p["evidence"] = p.apply(lambda r: f"{r.notice_type} {r.pub_no} published {r.pub_date:%Y-%m-%d}"
                            + (f", says call expected {r.future_notice:%Y-%m-%d}" if pd.notna(r.future_notice) else ""), axis=1)
    return _finish(p)


# --------------------------------------------------------------------------- R1 contract clock
def contract_ends(n: pd.DataFrame) -> pd.DataFrame:
    """One row per awarded procedure with its best estimate of the contract end date.

    Order of evidence (first available wins), all from public notices:
      a) BT-537 end date stated on the award or on the call of the same procedure
      b) BT-536 start + BT-36 duration
      c) contract conclusion date (award) + BT-36 duration
      d) award publication date + BT-36 duration
    BT-36 / BT-537 / BT-58 are borrowed from the call notice of the same procedure when the
    award notice leaves them out (joined on procedure_id)."""
    aw = n[(n.form_type == "result") & (n.n_lot_won > 0)].copy()
    cn = n[n.form_type == "competition"].sort_values("pub_date").drop_duplicates("procedure_id", keep="last")
    cn = cn.set_index("procedure_id")[["duration_m_max", "start_min", "end_max", "max_renewals",
                                         "framework", "recurrent", "recurrence_desc", "pub_no", "pub_date",
                                         "bids_min"]]
    cn.columns = ["cn_" + c for c in cn.columns]
    aw = aw.join(cn, on="procedure_id")
    for c in ("duration_m_max", "start_min", "end_max", "max_renewals"):
        aw[c] = aw[c].fillna(aw["cn_" + c])
    aw["framework"] = aw.framework | aw.cn_framework.fillna(False).astype(bool)
    aw["recurrent"] = aw.recurrent | aw.cn_recurrent.fillna(False).astype(bool)
    aw["recurrence_desc"] = aw.recurrence_desc.fillna(aw.cn_recurrence_desc)

    dur = _months(aw.duration_m_max)
    end, how = aw.end_max.copy(), pd.Series(np.where(aw.end_max.notna(), "BT-537 end date", None), index=aw.index)
    for base, label in ((aw.start_min, "BT-536 start + BT-36 duration"),
                        (aw.conclusion_min, "contract conclusion + BT-36 duration"),
                        (aw.pub_date, "award publication + BT-36 duration")):
        fill = end.isna() & base.notna() & dur.notna()
        end[fill] = base[fill] + dur[fill]
        how[fill] = label
    aw["contract_end"] = end
    aw["end_basis"] = how
    aw = aw[aw.contract_end.notna()]
    # keep the latest award notice per procedure (later notices add lots / corrections)
    aw = aw.sort_values("pub_date").drop_duplicates(["procedure_id"], keep="last") if aw.procedure_id.notna().any() else aw
    return aw


def r1_contract_clock(n: pd.DataFrame, lead_lo_m=-2.0, lead_hi_m=15.0, min_dur_m=6.0) -> pd.DataFrame:
    """A contract is ending: the buyer must re-tender (or extend). Window = [end - lead_hi, end - lead_lo].
    Variants split by explicit incumbent-weakness facts so each can be scored on its own."""
    aw = contract_ends(n)
    total_dur = (aw.contract_end - aw.pub_date).dt.days / 30.4375
    aw = aw[(aw.duration_m_max.isna() | (aw.duration_m_max >= min_dur_m)) & (total_dur >= min_dur_m - 3)]
    aw = aw[aw.contract_end > aw.pub_date + pd.Timedelta(days=90)]
    aw["window_start"] = aw.contract_end - _months(lead_hi_m)
    aw["window_end"] = aw.contract_end - _months(lead_lo_m)
    aw["window_start"] = aw[["window_start", "pub_date"]].max(axis=1)
    single = aw.bids_min.eq(1)
    negot = aw.procedure_type.isin(["neg-wo-call", "oth-single"])
    aw["rule"] = np.select([single, negot], ["R1b_expiry_single_bid", "R1c_expiry_no_competition"], "R1a_contract_expiry")
    aw["evidence"] = aw.apply(lambda r: (
        f"award {r.pub_no} ({r.pub_date:%Y-%m-%d}) to {', '.join(r.winners[:2]) or '?'}"
        f"; contract ends {r.contract_end:%Y-%m-%d} [{r.end_basis}]"
        + (f"; {int(r.bids_min)} bid(s)" if pd.notna(r.bids_min) else "")
        + (f"; up to {int(r.max_renewals)} renewal(s)" if pd.notna(r.max_renewals) and r.max_renewals > 0 else "")
        + ("; framework" if r.framework else "")), axis=1)
    return _finish(aw)


# --------------------------------------------------------------------------- R2 buyer says it recurs
YEAR = re.compile(r"\b(20[2-4]\d)\b")
NUM = r"(\d{1,2}|one|two|three|four|five|six|un|deux|trois|quatre|cinq|ein|zwei|drei|vier|fünf|jeden|dwa|trzy|cztery)"
UNIT_RX = {
    12: r"(year|years|an|ans|année|années|jahr|jahre|jahren|rok|lata|lat|año|años|anno|anni|ano|anos|jaar|jaren|vuosi|vuoden|år|aasta|metai|gadi|godin|години|година|ani|év|let|roky|έτη|έτος)",
    1: r"(month|months|mois|monat|monate|monaten|miesiąc|miesięcy|miesiące|mes|meses|mese|mesi|maand|maanden|kuukausi|kuukauden|månad|månader|kuud|mėnes|mēneš|mjesec|месеца|месец|luni|lună|hónap|měsíc|mesiac|μήνες)",
}
WORDNUM = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "un": 1, "deux": 2, "trois": 3,
           "quatre": 4, "cinq": 5, "ein": 1, "zwei": 2, "drei": 3, "vier": 4, "fünf": 5, "jeden": 1, "dwa": 2,
           "trzy": 3, "cztery": 4}
ANNUAL = re.compile(r"(annual|annually|every year|yearly|chaque année|annuel|jährlich|jedes jahr|corocznie|co roku|"
                    r"anual|annuale|ogni anno|jaarlijks|vuosittain|årlig|varje år|każdego roku|ежегодно|всяка година|anual)", re.I)


MONTHS = [  # en|fr|de|es|it|pt|nl|fi|sv|pl|cs (prefix stems)
    "jan|janv|januar|enero|genn|janeiro|tammi|januari|stycz|led",
    "feb|févr|fevr|febr|febrero|febbr|fever|helmi|lut|únor|unor",
    "mar|mars|märz|marz|marzo|março|maalis|marzec|marc|břez|brez",
    "apr|avr|abril|aprile|huhti|kwie|dub",
    "may|mai|mayo|maggio|maio|mei|touko|maj|květ|kvet",
    "jun|juin|juni|junio|giugno|junho|kesä|kesa|czerw|červen|cerven",
    "jul|juil|juli|julio|luglio|julho|heinä|heina|lip|červenec",
    "aug|août|aout|agosto|elo|augusti|sierp|srp",
    "sep|sept|septiembre|settembre|setembro|syys|wrze|září|zari",
    "oct|okt|octubre|ottobre|outubro|loka|paźd|pazd|říj|rij",
    "nov|noviembre|novembre|novembro|marras|listop|listopad",
    "dec|déc|dez|dezember|diciembre|dicembre|dezembro|joulu|grud|pros",
]


def parse_recurrence(text: str, ref: pd.Timestamp):
    """Explicit timing in BT-95 'estimated timing for further notices'. Returns (start, end, rule_text)."""
    if not isinstance(text, str) or not text.strip():
        return None
    t = text.lower()
    years = sorted({int(y) for y in YEAR.findall(t) if int(y) >= ref.year})
    for months, unit in UNIT_RX.items():
        m = re.search(NUM + r"\s*\(?\d*\)?\s*" + unit, t)
        if m:
            k = m.group(1)
            k = int(k) if k.isdigit() else WORDNUM.get(k)
            if k:
                c = ref + _months(k * months)
                return c - _months(4), c + _months(4), f"'{m.group(0)}' after {ref:%Y-%m-%d}"
    if ANNUAL.search(t):
        c = ref + _months(12)
        return c - _months(3), c + _months(3), f"'{ANNUAL.search(t).group(0)}' -> ~12 months"
    if years:
        y = years[0]
        for mi, names in enumerate(MONTHS, 1):
            if re.search(r"\b(" + names + r")\w*\.?\s*(?:de\s+|di\s+)?" + str(y), t):
                c = pd.Timestamp(y, mi, 15)
                return c - _months(3), c + _months(3), f"names month {mi:02d}/{y}"
        q = re.search(r"\b([1-4])\s*[\.\s]*(?:q|quart|trim|kv|kvartal|vuosineljännes|quarter)\w*\W{0,3}" + str(y), t) or \
            re.search(r"\bq([1-4])\W{0,3}" + str(y), t)
        if q:
            c = pd.Timestamp(y, 3 * int(q.group(1)) - 1, 15)
            return c - _months(3), c + _months(3), f"names quarter Q{q.group(1)}/{y}"
        hs = re.search(r"\b(1|2|premier|second|1er|2e|2nd|1st)\w*\s*(?:semestre|semester|half|halbjahr|puolivuoti)\w*\W{0,4}" + str(y), t)
        if hs:
            first = hs.group(1) in ("1", "premier", "1er", "1st")
            c = pd.Timestamp(y, 4 if first else 10, 1)
            return c - _months(4), c + _months(4), f"names {'first' if first else 'second'} half of {y}"
        return pd.Timestamp(y - 1, 7, 1), pd.Timestamp(y, 12, 31), f"mentions year {y}"
    return None


def r2_declared_recurrence(n: pd.DataFrame) -> pd.DataFrame:
    """The buyer itself states (eForms BT-94/BT-95) that the purchase recurs and when."""
    x = n[(n.form_type.isin(["competition", "result"])) & n.recurrent].copy()
    x = x.sort_values("pub_date").drop_duplicates("procedure_id", keep="first")
    out = []
    for r in x.itertuples():
        got = parse_recurrence(r.recurrence_desc, r.pub_date)
        if got is None:
            continue
        ws, we, why = got
        if we <= r.pub_date:
            continue
        out.append({**r._asdict(), "window_start": max(ws, r.pub_date), "window_end": we,
                    "rule": "R2_declared_recurrence",
                    "evidence": f"{r.notice_type} {r.pub_no} ({r.pub_date:%Y-%m-%d}) BT-95 says: "
                                f"\"{str(r.recurrence_desc)[:160]}\" -> {why}"})
    return _finish(pd.DataFrame(out)) if out else pd.DataFrame(columns=PRED_COLS)


# --------------------------------------------------------------------------- R3 failed procedure
def r3_failed_relaunch(n: pd.DataFrame, horizon_m=9.0) -> pd.DataFrame:
    """Award notice reports lots closed with no winner (BT-142 = clos-nw): the need is still
    there, so the buyer relaunches soon."""
    x = n[(n.form_type == "result") & (n.n_lot_closed_nw > 0)].copy()
    x["window_start"] = x.pub_date
    x["window_end"] = x.pub_date + _months(horizon_m)
    x["rule"] = np.where(x.n_lot_won == 0, "R3a_all_lots_failed", "R3b_some_lots_failed")
    x["evidence"] = x.apply(lambda r: f"result {r.pub_no} ({r.pub_date:%Y-%m-%d}): {r.n_lot_closed_nw} of "
                            f"{r.n_lot_results} lots closed without a winner (BT-142)", axis=1)
    return _finish(x)


# --------------------------------------------------------------------------- R4 modification
def r4_modification(n: pd.DataFrame, horizon_m=12.0) -> pd.DataFrame:
    """A running contract is modified (can-modif). Extensions/top-ups buy time; the next call follows."""
    x = n[n.form_type == "cont-modif"].copy()
    x["window_start"] = x.pub_date
    x["window_end"] = x.pub_date + _months(horizon_m)
    txt = (x.modification_desc.fillna("") + " " + x.modification_reason.fillna("")).str.lower()
    ext = txt.str.contains(r"extens|prolong|verläng|prolongation|przedłuż|proroga|prórroga|prorrog|jatk|förläng|verleng|pikend|продълж|prelung", regex=True)
    x["rule"] = np.where(ext, "R4a_extension", "R4b_other_modification")
    x["evidence"] = x.apply(lambda r: f"modification {r.pub_no} ({r.pub_date:%Y-%m-%d}): "
                            f"\"{str(r.modification_desc or r.modification_reason)[:140]}\"", axis=1)
    return _finish(x)


# --------------------------------------------------------------------------- R7 buyer rhythm
def r7_rhythm(n: pd.DataFrame, k=4, episode_gap_d=180, min_cycle_d=300, max_cycle_d=2200) -> pd.DataFrame:
    """The buyer re-buys the same CPV class on a cycle. Calls within 180 days form one 'episode'.
    R7a: one previous cycle seen -> expect the next one after the same gap (+-max(90 d, 20%)).
    R7b: two consecutive cycles agree within max(120 d, 25%) -> expect the next (tighter evidence)."""
    from harness import cpv_prefixes
    c = n[n.form_type == "competition"][["buyer_key", "pub_date", "pub_no", "cpvs", "title", "buyer_name",
                                         "buyer_country"]].copy()
    c["cpvk"] = c.cpvs.apply(lambda x: cpv_prefixes(x, k))
    c = c.explode("cpvk").dropna(subset=["cpvk", "buyer_key"]).sort_values(["buyer_key", "cpvk", "pub_date"])
    g = c.groupby(["buyer_key", "cpvk"], sort=False, observed=True)
    gap = g.pub_date.diff().dt.days
    c = c[gap.isna() | (gap > episode_gap_d)]  # episode starts only
    g = c.groupby(["buyer_key", "cpvk"], sort=False, observed=True)
    c["gap1"] = g.pub_date.diff().dt.days
    c["gap2"] = g.gap1.shift(1)
    c["prev_no"] = g.pub_no.shift(1)
    c["prev_date"] = g.pub_date.shift(1)
    c["prev2_date"] = g.pub_date.shift(2)
    c = c[c.gap1.between(min_cycle_d, max_cycle_d)]
    agree = c.gap2.notna() & ((c.gap1 - c.gap2).abs() <= np.maximum(120, 0.25 * c.gap1))
    cyc = np.where(agree, (c.gap1 + c.gap2) / 2, c.gap1)
    tol = np.maximum(90, 0.2 * cyc)
    c["window_start"] = c.pub_date + pd.to_timedelta(cyc - tol, unit="D")
    c["window_end"] = c.pub_date + pd.to_timedelta(cyc + tol, unit="D")
    c["rule"] = np.where(agree, "R7b_rhythm_confirmed", "R7a_rhythm_once")
    c["cpvs"] = c.cpvk.apply(lambda x: [x])
    c["procedure_id"] = None
    d = lambda s: s.dt.strftime("%Y-%m-%d")  # noqa: E731
    c["evidence"] = ("buyer tendered CPV " + c.cpvk + " on " + np.where(agree, d(c.prev2_date) + ", ", "")
                     + d(c.prev_date) + " and " + d(c.pub_date) + " (" + c.pub_no + "): cycle ~"
                     + (pd.Series(cyc, index=c.index) / 30.4).round().astype(int).astype(str) + " months")
    return _finish(c)


def _finish(df: pd.DataFrame) -> pd.DataFrame:
    df = df.rename(columns={"pub_date": "signal_date", "pub_no": "source_pub_no",
                            "procedure_id": "source_procedure_id"})
    df = df[df.buyer_key.notna() & df.window_end.notna() & (df.window_end >= df.window_start)]
    extra = [c for c in ("buyer_name", "buyer_country", "title", "cpv_main", "contract_end", "bids_min",
                         "winners", "framework", "est_value", "total_value") if c in df.columns]
    return df[PRED_COLS + extra].reset_index(drop=True)


ALL_RULES = [r0_pin, r1_contract_clock, r2_declared_recurrence, r3_failed_relaunch, r4_modification, r7_rhythm]
