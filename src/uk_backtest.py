"""Out-of-sample country test on UK Find a Tender (OCDS), using the same rules and scoring as the EU backtest.

The UK left TED in 2021, so none of these notices was used to design or tune any rule.
  UK-R1  contract clock: contract end from contracts/awards period.endDate, else the procedure's lot
         contractPeriod (endDate, or award date + durationInDays); window [end - 15 m, end + 2 m]
  UK-R0  baseline: the buyer's own planning / pipeline notices (tag "planning"); window [pub, futureNoticeDate
         + 3 m] or [pub, pub + 12 m]
Hit: a "tender" release by the same buyer (normalised name; FTS party ids change per notice) in the same 4-digit CPV class, inside the window,
after the signal, from a different ocid. Strict hit: also title word overlap (Jaccard >= 0.25). Null: the
chance that a random window of the same length after the signal catches such a call. Only windows that end
before the last release date are scored. Output: data/out/uk_summary.csv, data/out/uk_cases.md
"""
import glob
import gzip
import json
import os
import re

import numpy as np
import pandas as pd
import sys
sys.path.insert(0, os.path.dirname(__file__))
from build_tables import norm_name  # noqa: E402

ROOT = os.path.join(os.path.dirname(__file__), "..")
OUT = os.path.join(ROOT, "data", "out")
DAY = pd.Timedelta(days=1)


def _d(s):
    try:
        return pd.Timestamp(s[:10]) if s else pd.NaT
    except (ValueError, TypeError):
        return pd.NaT


def _cpvs(t):
    out = set()
    c = (t.get("classification") or {})
    if c.get("scheme") == "CPV" and c.get("id"):
        out.add(c["id"][:4])
    for it in t.get("items") or []:
        for c in it.get("additionalClassifications") or []:
            if c.get("scheme") == "CPV" and c.get("id"):
                out.add(c["id"][:4])
    return sorted(out)


def load():
    calls, plans, ends = [], [], []
    lotdur = {}
    for f in sorted(glob.glob(os.path.join(ROOT, "data", "uk", "fts", "*.jsonl.gz")) + glob.glob(os.path.join(ROOT, "data", "uk", "fts2", "*.jsonl.gz"))):
        for line in gzip.open(f, "rt", encoding="utf-8"):
            r = json.loads(line)
            tag, t = set(r.get("tag") or []), r.get("tender") or {}
            buyer = norm_name((r.get("buyer") or {}).get("name"))  # FTS party ids are per notice, not per buyer
            if not buyer:
                continue
            pub, cp = _d(r.get("date")), _cpvs(t)
            base = dict(ocid=r["ocid"], buyer=buyer, buyer_name=(r.get("buyer") or {}).get("name"), pub=pub,
                        cpvs=cp, title=t.get("title"), notice=r.get("id"))
            for lot in t.get("lots") or []:
                p = lot.get("contractPeriod") or {}
                if p.get("endDate") or p.get("durationInDays"):
                    lotdur.setdefault(r["ocid"], (_d(p.get("endDate")), p.get("durationInDays")))
            if "tender" in tag:
                calls.append(base)
            if "planning" in tag and "tender" not in tag:
                fut = _d((t.get("communication") or {}).get("futureNoticeDate"))
                plans.append({**base, "future": fut})
            if "award" in tag or "contract" in tag:
                end, signed = pd.NaT, pd.NaT
                for k in (r.get("contracts") or []) + (r.get("awards") or []):
                    p = k.get("period") or k.get("contractPeriod") or {}
                    end = max(end, _d(p.get("endDate"))) if pd.notna(end) else _d(p.get("endDate"))
                    signed = signed if pd.notna(signed) else _d(k.get("dateSigned") or k.get("date"))
                ends.append({**base, "end": end, "signed": signed if pd.notna(signed) else pub})
    C, P, E = pd.DataFrame(calls), pd.DataFrame(plans), pd.DataFrame(ends)
    # fill missing ends from the procedure's lot contractPeriod
    miss = E.end.isna()
    lot = E.loc[miss, "ocid"].map(lotdur)
    lot_end = lot.map(lambda x: x[0] if isinstance(x, tuple) else pd.NaT)
    lot_dur = lot.map(lambda x: x[1] if isinstance(x, tuple) else np.nan).astype(float)
    E.loc[miss, "end"] = lot_end.where(lot_end.notna(), E.loc[miss, "signed"] + pd.to_timedelta(lot_dur, unit="D"))
    E["end_source"] = np.where(miss, "lot contractPeriod", "contract period")
    E = E.dropna(subset=["end"])
    E = E[(E.end > E.signed) & (E.end < E.signed + pd.DateOffset(years=20))]
    return C, P, E.drop_duplicates(["ocid"])


def words(s):
    return set(re.findall(r"[a-z0-9]{4,}", str(s).lower()))


def score(pred, C, data_end):
    c = C.explode("cpvs").dropna(subset=["cpvs"]).rename(columns={"cpvs": "cpvk"})
    idx = {k: g.sort_values("pub") for k, g in c.groupby(["buyer", "cpvk"])}
    days = {k: np.sort(g.pub.values.astype("datetime64[D]").astype(np.int64)) for k, g in idx.items()}
    rows = []
    for p in pred.itertuples():
        if p.ws > data_end or p.we > data_end:
            continue
        hit = strict = None
        null_hits, null_n = 0, 0
        L = (p.we - p.ws).days
        for k in p.cpvs:
            g = idx.get((p.buyer, k))
            if g is None:
                continue
            m = g[(g.pub >= p.ws) & (g.pub <= p.we) & (g.pub > p.sig) & ((g.ocid != p.ocid) | (p.rule != "UK-R1_contract_expiry"))]
            if len(m):
                if hit is None or m.pub.iloc[0] < hit.pub:
                    hit = m.iloc[0]
                wa = words(p.title)
                for q in m.itertuples():
                    wb = words(q.title)
                    if wa and wb and len(wa & wb) / len(wa | wb) >= 0.25:
                        strict = strict if strict is not None and strict.pub <= q.pub else q
                        break
        # null: windows of length L starting at each day between signal and data_end - L
        lo, hi = int(np.datetime64(p.sig.date(), "D").astype(np.int64)), int(np.datetime64(data_end.date(), "D").astype(np.int64)) - L
        if hi > lo:
            starts = np.linspace(lo, hi, 40).astype(np.int64)
            ok = np.zeros(len(starts), bool)
            for k in p.cpvs:
                arr = days.get((p.buyer, k))
                if arr is None:
                    continue
                a = np.searchsorted(arr, starts, "left")
                b = np.searchsorted(arr, starts + L, "right")
                ok |= b > a
            null_hits, null_n = ok.sum(), len(starts)
        past = sum(int(np.searchsorted(days[(p.buyer, k)], lo) - np.searchsorted(days[(p.buyer, k)], lo - 3 * 365))
                   for k in p.cpvs if (p.buyer, k) in days)
        rows.append(dict(rule=p.rule, buyer=p.buyer, buyer_name=p.buyer_name, sig=p.sig, ws=p.ws, we=p.we,
                         notice=p.notice, title=p.title, evidence=p.evidence,
                         hit=hit is not None, hit_date=None if hit is None else hit.pub,
                         hit_notice=None if hit is None else hit.notice, hit_title=None if hit is None else hit.title,
                         hit_strict=strict is not None, strict_notice=None if strict is None else strict.notice,
                         strict_title=None if strict is None else strict.title,
                         strict_date=None if strict is None else strict.pub,
                         null=null_hits / null_n if null_n else np.nan, rare=past <= 1))
    return pd.DataFrame(rows)


def main():
    C, P, E = load()
    data_end = C.pub.max()
    print(f"UK: {len(C):,} calls, {len(P):,} planning notices, {len(E):,} contracts with an end date; data to {data_end:%Y-%m-%d}")
    r1 = E.assign(rule="UK-R1_contract_expiry", sig=E.pub, ws=E.end - pd.DateOffset(months=15), we=E.end + pd.DateOffset(months=2),
                  evidence="award " + E.notice + " says the contract ends " + E.end.dt.strftime("%Y-%m-%d") + " (" + E.end_source + ")")
    r1["ws"] = r1[["ws", "sig"]].max(axis=1)
    fut = P.future.where(P.future.notna() & (P.future > P.pub), P.pub + pd.DateOffset(months=9))
    r0 = P.assign(rule="UK-R0_planning_notice", sig=P.pub, ws=P.pub, we=fut + pd.DateOffset(months=3),
                  evidence="planning notice " + P.notice)
    pred = pd.concat([r1, r0], ignore_index=True)
    pred = pred[pred.cpvs.map(len) > 0]
    S = score(pred, C, data_end)
    S.to_parquet(os.path.join(OUT, "uk_scored.parquet"), index=False)
    g = S.groupby("rule")
    T = pd.DataFrame({"predictions": g.size(), "precision": g.hit.mean(), "null": g.null.mean(),
                      "strict_precision": g.hit_strict.mean()})
    T["lift"] = T.precision / T.null
    rr = S[S.rare].groupby("rule")
    T["rare_predictions"], T["rare_precision"], T["rare_null"] = rr.size(), rr.hit.mean(), rr.null.mean()
    T["rare_lift"] = T.rare_precision / T.rare_null
    T["rare_strict_precision"] = rr.hit_strict.mean()
    T.to_csv(os.path.join(OUT, "uk_summary.csv"))
    print(T.round(3).to_string())
    K = S[S.hit_strict & S.rule.str.startswith("UK-R1") & (S.null <= 0.35)].sort_values("sig").drop_duplicates("buyer").head(15)
    L = ["# UK out-of-sample cases (contract clock, strict hits)", ""]
    for r in K.itertuples():
        L += [f"## {r.buyer_name}", f"- Signal public {r.sig:%Y-%m-%d}: {r.evidence}; \"{str(r.title)[:140]}\"",
              f"- Window {r.ws:%Y-%m-%d} to {r.we:%Y-%m-%d}; call published {pd.Timestamp(r.strict_date):%Y-%m-%d}: "
              f"\"{str(r.strict_title)[:140]}\" (notice {r.strict_notice})", f"- Random-timing null {r.null:.0%}", ""]
    open(os.path.join(OUT, "uk_cases.md"), "w", encoding="utf-8").write("\n".join(L))


if __name__ == "__main__":
    main()
