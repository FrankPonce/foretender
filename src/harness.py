"""Backtest harness for precursor rules.

A rule emits *predictions*: "buyer B will publish a call for tenders in CPV family C between
window_start and window_end", each carrying the public notice that triggered it (signal_date,
source_pub_no) and a human-readable `evidence` string. Nothing else is allowed in.

Scoring (all explicit):
  hit         a competition notice by the same buyer_key, sharing a CPV prefix of length
              CPV_K with the prediction, published inside the window and strictly after the
              signal, from a different procedure than the signal.
  lead_days   hit.pub_date - signal_date            (how early we knew)
  null_rate   chance that a window of the same length, dropped uniformly at random between
              the signal date and the end of data (max 36 months), contains such a notice.
              This is the "the buyer tenders this stuff all the time anyway" baseline.
  lift        precision / mean(null_rate)
  pin_before  did the buyer also publish a PIN / market consultation for that CPV family
              before the call? If not, our rule saw something the PIN channel never showed.
"""
from __future__ import annotations

import bisect
import os

import duckdb
import numpy as np
import pandas as pd

ROOT = os.path.join(os.path.dirname(__file__), "..")
NOTICES = os.path.join(ROOT, "data", "ted", "notices.parquet")

CPV_K = 4  # CPV class level (e.g. 3913 = furniture for offices / schools ...)
COMPETITION = ("competition",)
PLANNING = ("planning", "consultation")
NULL_HORIZON_DAYS = 3 * 365

PRED_COLS = ["rule", "buyer_key", "cpvs", "signal_date", "window_start", "window_end",
             "source_pub_no", "source_procedure_id", "evidence"]


HEAVY = {"winner_ids", "winner_sizes", "winner_countries", "option_desc", "renewal_desc",
         "buyer_city", "title_lang", "est_cur", "total_cur", "deadline_min"}


def load_notices(path: str = NOTICES) -> pd.DataFrame:
    import pyarrow.parquet as pq
    cols = [c for c in pq.read_schema(path).names if c not in HEAVY]
    df = pd.read_parquet(path, columns=cols)
    for c in ("form_type", "notice_type", "procedure_type", "buyer_country", "schema", "framework_kind",
              "buyer_legal_type", "main_activity"):
        if c in df:
            df[c] = df[c].astype("category")
    for c in df.columns:
        if str(df[c].dtype).startswith("datetime64"):
            v = df[c]
            df[c] = v.where((v >= pd.Timestamp("1990-01-01")) & (v <= pd.Timestamp("2100-01-01"))).astype("datetime64[ns]")
    # sanity rules for typed-in values (documented, counted): a duration over 20 years or a date more than
    # 25 years from publication is a typo (e.g. "31122024" entered as months) -> treated as missing
    bad_d = ~df.duration_m_max.between(0.03, 240)
    df.loc[bad_d, "duration_m_max"] = np.nan
    for c in ("start_min", "end_max", "future_notice", "conclusion_min"):
        if c in df:
            lo, hi = df.pub_date - pd.DateOffset(years=25), df.pub_date + pd.DateOffset(years=25)
            df.loc[(df[c] < lo) | (df[c] > hi), c] = pd.NaT
    df["max_renewals"] = df.max_renewals.where(df.max_renewals.between(0, 20))
    df["cpvs"] = df["cpvs"].apply(lambda x: list(x) if x is not None else [])
    return df


def cpv_prefixes(cpvs, k=CPV_K):
    return sorted({c[:k] for c in cpvs if isinstance(c, str) and len(c) >= k})


class Harness:
    def __init__(self, notices: pd.DataFrame, cpv_k: int = CPV_K):
        self.n = notices
        self.k = cpv_k
        self.data_start = notices.pub_date.min()
        self.data_end = notices.pub_date.max()
        comp = notices[notices.form_type.isin(COMPETITION)]
        self.comp = self._explode(comp)
        cf = comp[["pub_no", "buyer_key", "pub_date", "procedure_id", "title", "cpvs"]].copy()
        cf["cpv5"] = cf.cpvs.apply(lambda c: cpv_prefixes(c, 5))
        self.comp_full = cf.explode("cpv5").dropna(subset=["cpv5", "buyer_key"]).drop(columns="cpvs")
        plan = notices[notices.form_type.isin(PLANNING)]
        self.plan = self._explode(plan)
        # (buyer, cpvk) -> sorted array of competition dates (as int days) for the null model
        c = self.comp.sort_values(["buyer_key", "cpvk", "pub_date"])
        days = c.pub_date.values.astype("datetime64[D]").astype(np.int64)
        idx = c.groupby(["buyer_key", "cpvk"], sort=False, observed=True).indices
        self._dates = {k: days[v] for k, v in idx.items()}

    def _explode(self, df):
        x = df[["pub_no", "buyer_key", "pub_date", "procedure_id", "title", "cpvs", "notice_type"]].copy()
        x["cpvk"] = x.cpvs.apply(lambda c: cpv_prefixes(c, self.k))
        x = x.explode("cpvk").dropna(subset=["cpvk", "buyer_key"])
        return x.drop(columns=["cpvs"]).drop_duplicates(["pub_no", "cpvk"])

    # ------------------------------------------------------------------ scoring
    def score(self, preds: pd.DataFrame) -> pd.DataFrame:
        p = preds.reset_index(drop=True).copy()
        p["pred_id"] = np.arange(len(p))
        p["cpvk"] = p.cpvs.apply(lambda c: cpv_prefixes(c, self.k))
        pe = p[["pred_id", "buyer_key", "cpvk", "signal_date", "window_start", "window_end",
                "source_procedure_id"]].explode("cpvk").dropna(subset=["cpvk"])
        comp = self.comp
        con = duckdb.connect()
        con.register("pe", pe)
        con.register("comp", comp)
        hits = con.execute("""
            SELECT pe.pred_id, comp.pub_no AS hit_pub_no, comp.pub_date AS hit_date,
                   comp.title AS hit_title, comp.cpvk AS hit_cpvk
            FROM pe JOIN comp
              ON pe.buyer_key = comp.buyer_key AND pe.cpvk = comp.cpvk
             AND comp.pub_date >= pe.window_start AND comp.pub_date <= pe.window_end
             AND comp.pub_date > pe.signal_date
             AND (pe.source_procedure_id IS NULL OR comp.procedure_id IS NULL
                  OR comp.procedure_id <> pe.source_procedure_id)
            QUALIFY row_number() OVER (PARTITION BY pe.pred_id ORDER BY comp.pub_date) = 1
        """).df()
        p = p.merge(hits, on="pred_id", how="left")
        p["hit"] = p.hit_pub_no.notna()

        # STRICT hit: same object, not just same class. 5-digit CPV + title word overlap (Jaccard >= 0.25,
        # words of >= 4 letters). Only for predictions that carry a title of the signalling notice.
        if "title" in p.columns:
            pt = p[["pred_id", "buyer_key", "cpvs", "signal_date", "window_start", "window_end",
                    "source_procedure_id", "title"]].dropna(subset=["title"]).copy()
            pt["cpv5"] = pt.cpvs.apply(lambda c: cpv_prefixes(c, 5))
            pt = pt.explode("cpv5").dropna(subset=["cpv5"]).drop(columns="cpvs")
            con.register("pt", pt)
            con.register("cfull", self.comp_full)
            strict = con.execute("""
                WITH c AS (SELECT * FROM cfull),
                j AS (
                  SELECT pt.pred_id, c.pub_no, c.pub_date,
                    list_distinct(list_filter(regexp_split_to_array(lower(pt.title), '[^[:alnum:]]+'), lambda x: length(x) >= 4)) AS a,
                    list_distinct(list_filter(regexp_split_to_array(lower(c.title), '[^[:alnum:]]+'), lambda x: length(x) >= 4)) AS b
                  FROM pt JOIN c ON pt.buyer_key = c.buyer_key AND pt.cpv5 = c.cpv5
                   AND c.pub_date BETWEEN pt.window_start AND pt.window_end AND c.pub_date > pt.signal_date
                   AND (pt.source_procedure_id IS NULL OR c.procedure_id IS NULL OR c.procedure_id <> pt.source_procedure_id))
                SELECT pred_id, min(pub_date) AS strict_date, arg_min(pub_no, pub_date) AS strict_pub_no
                FROM j WHERE len(a) > 0 AND len(b) > 0
                  AND len(list_intersect(a, b)) * 1.0 / len(list_distinct(list_concat(a, b))) >= 0.25
                GROUP BY 1
            """).df()
            p = p.merge(strict, on="pred_id", how="left")
            p["hit_strict"] = p.strict_pub_no.notna()
        else:
            p["hit_strict"] = False

        # RARE pair: buyer published <= 1 call in this CPV class during the 3 years before the signal
        def past3(b, cks, s):
            lo = int(np.datetime64(s.date(), "D").astype(np.int64))
            tot = 0
            for c in cks:
                arr = self._dates.get((b, c))
                if arr is not None:
                    tot += bisect.bisect_left(arr, lo) - bisect.bisect_left(arr, lo - 3 * 365)
            return tot
        p["past_calls_3y"] = [past3(b, c, s) for b, c, s in zip(p.buyer_key, p.cpvk, p.signal_date)]
        p["rare_pair"] = p.past_calls_3y <= 1
        p["lead_days"] = (p.hit_date - p.signal_date).dt.days

        # PIN / market consultation for the same buyer+CPV family before the hit (within 2 years)
        h = p[p.hit][["pred_id", "buyer_key", "hit_cpvk", "hit_date", "signal_date"]]
        con.register("h", h)
        con.register("plan", self.plan)
        pins = con.execute("""
            SELECT h.pred_id, min(plan.pub_date) AS pin_date
            FROM h JOIN plan ON h.buyer_key = plan.buyer_key AND h.hit_cpvk = plan.cpvk
             AND plan.pub_date < h.hit_date AND plan.pub_date >= h.hit_date - INTERVAL 730 DAY
            GROUP BY 1
        """).df()
        p = p.merge(pins, on="pred_id", how="left")
        p["pin_before"] = p.pin_date.notna()
        p["days_before_pin"] = (p.pin_date - p.signal_date).dt.days

        # observability: the whole window must lie inside the data we have
        p["observable"] = (p.window_end <= self.data_end) & (p.window_start >= self.data_start)
        p["null_rate"] = [self._null(b, c, s, ws, we) for b, c, s, ws, we in
                          zip(p.buyer_key, p.cpvk, p.signal_date, p.window_start, p.window_end)]
        return p.drop(columns=["cpvk"])

    def _null(self, buyer, cpvks, signal, ws, we):
        """P(random window of same length, placed after the signal, contains a matching call)."""
        L = (we - ws).days
        lo = int(np.datetime64(signal.date(), "D").astype(np.int64)) + 1
        hi_end = min(int(np.datetime64(self.data_end.date(), "D").astype(np.int64)), lo + NULL_HORIZON_DAYS)
        hi = hi_end - L  # last admissible window start
        if hi <= lo:
            return np.nan
        # window [s, s+L] contains date d  <=>  s in [d-L, d]; measure of the union over all d
        ivs = []
        for c in cpvks:
            arr = self._dates.get((buyer, c))
            if arr is None:
                continue
            i = bisect.bisect_left(arr, lo)
            j = bisect.bisect_right(arr, hi_end)
            ivs.extend((max(d - L, lo), min(d, hi)) for d in arr[i:j])
        ivs = sorted((a, b) for a, b in ivs if b >= a)
        covered, cur_a, cur_b = 0, None, None
        for a, b in ivs:
            if cur_b is None or a > cur_b:
                if cur_b is not None:
                    covered += cur_b - cur_a
                cur_a, cur_b = a, b
            else:
                cur_b = max(cur_b, b)
        if cur_b is not None:
            covered += cur_b - cur_a
        return covered / (hi - lo)


def summarise(scored: pd.DataFrame, by="rule", observable_only=True) -> pd.DataFrame:
    s = scored[scored.observable] if observable_only else scored
    g = s.groupby(by)
    out = pd.DataFrame({
        "predictions": g.size(),
        "hits": g.hit.sum(),
        "precision": g.hit.mean(),
        "null_rate": g.null_rate.mean(),
        "median_lead_days": g.apply(lambda x: x.loc[x.hit, "lead_days"].median()),
        "hits_without_pin": g.apply(lambda x: (x.hit & ~x.pin_before).sum()),
        "median_days_before_pin": g.apply(lambda x: x.loc[x.hit & x.pin_before, "days_before_pin"].median()),
        "median_window_days": g.apply(lambda x: (x.window_end - x.window_start).dt.days.median()),
    })
    out["lift"] = out.precision / out.null_rate
    out["share_hits_without_pin"] = out.hits_without_pin / out.hits
    if "hit_strict" in s:
        out["strict_precision"] = g.hit_strict.mean()
    if "rare_pair" in s:
        r = s[s.rare_pair].groupby(by)
        out["rare_predictions"] = r.size()
        out["rare_precision"] = r.hit.mean()
        out["rare_null"] = r.null_rate.mean()
        out["rare_lift"] = out.rare_precision / out.rare_null
        if "hit_strict" in s:
            out["rare_strict_precision"] = r.hit_strict.mean()
    return out.sort_values("lift", ascending=False)
