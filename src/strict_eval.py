"""Fair, strict evaluation of every rule that names a specific purchase, plus useful warning time.

Outcome (same for every rule): the buyer publishes a call for the SAME object: same buyer, same 5-digit CPV,
title word overlap (Jaccard >= JACC on words of >= 4 letters), from a different procedure, after the signal.

  strict precision  share of predictions whose window contains such a call
  strict null       for the same prediction, the share of equally long windows placed at random between the
                    signal and the data end that would contain such a call (same strict definition)
  unique opps       distinct calls caught; false alerts = predictions with no strict hit
  alert date        when the frozen rule would raise an actionable alert: max(signal date, window start)
  warning days      call date - alert date (useful warning), not call date - evidence date
  no prior PIN      no PIN / market consultation by the buyer in the same CPV class in the 2 years before the call
  PIN head start    for calls that did have a PIN: PIN date - alert date (positive = we alerted earlier)
  placebo           same buyer, object and window length, but the window offsets shuffled among predictions of the
                    same rule (5 permutations). placebo_lift = real precision / placebo precision on the same subset.

Calibration and test predictions with an observable window and a title are evaluated. R7 (rhythm) predictions carry no
title, so they are scored by the class-level metric only.
Outputs: data/out/strict_eval.csv (per rule), data/out/strict_scored.parquet (per prediction).
"""
import os
import sys

import duckdb
import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(__file__))
from harness import NOTICES  # noqa: E402

OUT = os.path.join(os.path.dirname(__file__), "..", "data", "out")
JACC = float(os.environ.get("JACC", "0.25"))
# generic procurement words that say nothing about the object; ignored by the title matcher
STOP = "['aanbesteding','accord','acquisition','acquisto','adquisicion','adquisición','affidamento','agreement','aperta','appalto','aquisição','arbeiten','ausschreibung','avtal','beschaffung','cadre','contract','contracts','contratacion','contratación','contrato','deliveries','delivery','diensten','dienstleistung','dienstleistungen','dienstverlening','divers','dobava','dodávka','dodávky','dostawa','dostawy','equipment','fornecimento','fornitura','forniture','fourniture','fournitures','framework','gara','goods','hankinnat','hankinta','lavori','leistung','leistungen','leverans','levering','leveringen','lieferung','lieferungen','lot','lots','maintenance','marche','marché','marchés','obras','offentliche','open','overeenkomst','palvelu','palvelut','poskytování','prestation','prestations','prestação','procedura','procedure','procurement','prodotti','product','products','provision','public','puitejärjestelyä','purchase','raamovereenkomst','rahmenvereinbarung','rahmenvertrag','ramavtal','realizacja','related','relativi','service','services','servicio','servicios','servizi','servizio','serviços','služby','storitve','suministro','suministros','supplies','supply','support','swiadczenie','system','systems','tender','tjänster','travaux','upphandling','usluga','usług','usługi','vari','various','vergabe','verschiedene','work','works','zakázka','zamowienie','zamówienie','öffentliche','świadczenie']"
NULL_STARTS = 60
PLACEBO_K = int(os.environ.get("PLACEBO_K", "5"))


def main():
    con = duckdb.connect()
    con.execute(f"SET memory_limit='{os.environ.get('DUCK_MEM', '150GB')}'; SET threads=32")
    sc = os.path.join(OUT, "scored.parquet")
    con.execute(f"""CREATE TABLE p AS SELECT pred_id, rule, buyer_key, buyer_name, buyer_country, signal_date,
                    window_start, window_end, source_pub_no, source_procedure_id, title, cpvs, evidence, split,
                    bids_min, winners, framework, contract_end, est_value, total_value, cpv_main, past_calls_3y,
                    rare_pair, null_rate AS class_null, hit AS class_hit
                    FROM read_parquet('{sc}') WHERE split IN ('calibration', 'test') AND observable AND title IS NOT NULL""")
    con.execute(f"""CREATE TABLE c AS SELECT DISTINCT pub_no, buyer_key, pub_date, procedure_id, title, substr(cpv, 1, 5) AS cpv5
                    FROM (SELECT pub_no, buyer_key, pub_date, procedure_id, title, unnest(cpvs) AS cpv
                          FROM read_parquet('{NOTICES}') WHERE form_type = 'competition' AND buyer_key IS NOT NULL)
                    WHERE length(cpv) >= 5""")
    con.execute(f"""CREATE TABLE pl AS SELECT DISTINCT buyer_key, substr(cpv, 1, 4) AS cpv4, pub_date
                    FROM (SELECT buyer_key, pub_date, unnest(cpvs) AS cpv FROM read_parquet('{NOTICES}')
                          WHERE form_type IN ('planning', 'consultation') AND buyer_key IS NOT NULL)""")
    data_end = con.execute("SELECT max(pub_date) FROM c").fetchone()[0]
    print(con.execute("SELECT rule, count(*) FROM p GROUP BY 1 ORDER BY 1").df().to_string(), flush=True)
    # every strictly similar call after the signal, at any time (needed for the strict null)
    m = con.execute(f"""
      WITH pc AS (SELECT DISTINCT pred_id, buyer_key, signal_date, source_procedure_id, title, substr(cpv, 1, 5) AS cpv5
                  FROM (SELECT *, unnest(cpvs) AS cpv FROM p) WHERE length(cpv) >= 5),
      j AS (SELECT pc.pred_id, c.pub_no, c.pub_date, c.title AS call_title,
              list_distinct(list_filter(regexp_split_to_array(lower(pc.title), '[^[:alnum:]]+'), lambda x: length(x) >= 4 AND NOT list_contains({STOP}, x))) AS a,
              list_distinct(list_filter(regexp_split_to_array(lower(c.title), '[^[:alnum:]]+'), lambda x: length(x) >= 4 AND NOT list_contains({STOP}, x))) AS b
            FROM pc JOIN c ON pc.buyer_key = c.buyer_key AND pc.cpv5 = c.cpv5 AND c.pub_date > pc.signal_date
             AND (pc.source_procedure_id IS NULL OR c.procedure_id IS NULL OR c.procedure_id <> pc.source_procedure_id))
      SELECT pred_id, pub_no, pub_date, call_title,
             len(list_intersect(a, b)) * 1.0 / len(list_distinct(list_concat(a, b))) AS jacc
      FROM j WHERE len(a) > 0 AND len(b) > 0
        AND len(list_intersect(a, b)) * 1.0 / len(list_distinct(list_concat(a, b))) >= {JACC}""").df()
    P = con.execute("SELECT * EXCLUDE (cpvs) FROM p").df()
    print(f"{len(P):,} predictions, {len(m):,} strictly similar later calls", flush=True)
    m = m.sort_values(["pred_id", "pub_date"])
    groups = {k: g for k, g in m.groupby("pred_id", sort=False)}
    days = {k: g.pub_date.values.astype("datetime64[D]").astype(np.int64) for k, g in groups.items()}
    end_d = np.datetime64(pd.Timestamp(data_end).date(), "D").astype(np.int64)
    null, hit_no, hit_date, hit_title, hit_j = [], [], [], [], []
    for r in P.itertuples():
        arr = days.get(r.pred_id)
        L = (r.window_end - r.window_start).days
        s = np.datetime64(r.signal_date.date(), "D").astype(np.int64)
        if arr is None:
            null.append(0.0); hit_no.append(None); hit_date.append(pd.NaT); hit_title.append(None); hit_j.append(np.nan)
            continue
        hi = end_d - L
        if hi > s:
            st = np.linspace(s, hi, NULL_STARTS).astype(np.int64)
            null.append(float((np.searchsorted(arr, st + L, "right") > np.searchsorted(arr, st, "left")).mean()))
        else:
            null.append(np.nan)
        g = groups[r.pred_id]
        g = g[(g.pub_date >= r.window_start) & (g.pub_date <= r.window_end)]
        if len(g):
            x = g.iloc[0]
            hit_no.append(x.pub_no); hit_date.append(x.pub_date); hit_title.append(x.call_title); hit_j.append(x.jacc)
        else:
            hit_no.append(None); hit_date.append(pd.NaT); hit_title.append(None); hit_j.append(np.nan)
    P["strict_null"], P["strict_pub_no"], P["strict_date"] = null, hit_no, pd.to_datetime(hit_date)
    P["strict_title"], P["strict_jacc"] = hit_title, hit_j
    P["strict_hit"] = P.strict_pub_no.notna()

    # PLACEBO timing: same buyer, same object, same window length, timing offsets shuffled within rule x split.
    # If the rule's dates carry information, real windows should catch the same-object call more often.
    rng = np.random.default_rng(7)
    sig = P.signal_date.values.astype("datetime64[D]").astype(np.int64)
    o_s = P.window_start.values.astype("datetime64[D]").astype(np.int64) - sig
    o_e = P.window_end.values.astype("datetime64[D]").astype(np.int64) - sig
    ph, pv = np.zeros(len(P)), np.zeros(len(P))
    keyarr = [days.get(x) for x in P.pred_id]
    for (_, _), idx in P.groupby(["rule", "split"]).indices.items():
        for _ in range(PLACEBO_K):
            perm = rng.permutation(idx)
            ws = sig[idx] + o_s[perm]
            we = ws + (o_e[idx] - o_s[idx])  # keep this alert's own window length; borrow only the timing
            ok = we <= end_d
            for j, i in enumerate(idx):
                if not ok[j]:
                    continue
                pv[i] += 1
                a = keyarr[i]
                if a is not None and np.searchsorted(a, we[j], "right") > np.searchsorted(a, max(ws[j], sig[i] + 1), "left"):
                    ph[i] += 1
    P["placebo_n"] = pv
    P["placebo_rate"] = np.where(pv > 0, ph / np.maximum(pv, 1), np.nan)
    P["alert_date"] = P[["signal_date", "window_start"]].max(axis=1)
    P["warning_days"] = (P.strict_date - P.alert_date).dt.days
    con.register("h", P[P.strict_hit][["pred_id", "buyer_key", "strict_date", "strict_pub_no"]])
    pins = con.execute("""
      SELECT h.pred_id, min(pl.pub_date) AS pin_date
      FROM h JOIN (SELECT DISTINCT pub_no, substr(cpv5, 1, 4) AS cpv4 FROM c) cc ON cc.pub_no = h.strict_pub_no
      JOIN pl ON pl.buyer_key = h.buyer_key AND pl.cpv4 = cc.cpv4
       AND pl.pub_date < h.strict_date AND pl.pub_date >= h.strict_date - INTERVAL 730 DAY
      GROUP BY 1""").df()
    P = P.merge(pins, on="pred_id", how="left")
    P["no_prior_pin"] = P.strict_hit & P.pin_date.isna()
    P["pin_head_start_days"] = (P.pin_date - P.alert_date).dt.days
    P.to_parquet(os.path.join(OUT, "strict_scored.parquet"), index=False)
    g = P.groupby(["split", "rule"])
    T = pd.DataFrame({
        "predictions": g.size(), "strict_hits": g.strict_hit.sum(),
        "unique_calls_caught": g.strict_pub_no.nunique(), "false_alerts": g.size() - g.strict_hit.sum(),
        "strict_precision": g.strict_hit.mean(), "strict_null": g.strict_null.mean(),
        "median_warning_days": g.apply(lambda x: x.loc[x.strict_hit, "warning_days"].median()),
        "p25_warning_days": g.apply(lambda x: x.loc[x.strict_hit, "warning_days"].quantile(0.25)),
        "hits_no_prior_pin": g.no_prior_pin.sum(),
        "median_pin_head_start_days": g.apply(lambda x: x.pin_head_start_days.median()),
        "placebo_subset": g.apply(lambda x: x.placebo_rate.notna().sum()),
        "real_precision_on_placebo_subset": g.apply(lambda x: x.loc[x.placebo_rate.notna(), "strict_hit"].mean()),
        "placebo_precision": g.placebo_rate.mean(),
    })
    T["placebo_lift"] = T.real_precision_on_placebo_subset / T.placebo_precision
    T["strict_lift"] = T.strict_precision / T.strict_null
    T["share_hits_no_prior_pin"] = T.hits_no_prior_pin / T.strict_hits
    T = T.sort_values(["split", "placebo_lift"], ascending=[True, False])
    T.to_csv(os.path.join(OUT, "strict_eval.csv"))
    pd.set_option("display.width", 250)
    print(T.round(3).to_string())


if __name__ == "__main__":
    main()
