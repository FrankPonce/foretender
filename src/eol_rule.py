"""R8: buyer-specific software end-of-life. A buyer's own notice names a product version; the vendor's published
end-of-support date for that version is known; so the buyer is expected to tender the replacement around that date.

Inputs : data/ted/notices.parquet + text.parquet (title + description), data/ref/eol/*.json (endoflife.date).
Signal : a notice (any type) by buyer B whose text names version V of product P, published at least 6 months
         before V's end of support. One prediction per (buyer, P, V), from the first such notice.
Alert  : max(mention date, EOL - 18 months)       Window: [EOL - 18 months, EOL + 12 months]
Outcome (strict): a call ('competition') by B, from another procedure, published after the mention, whose title or
         description names product family P (or its successor). Same definition for the null and the placebo.
Null   : placebo EOL dates. Every prediction gets the window of a randomly drawn OTHER version's EOL date
         (same buyer, same family target), K draws; placebo_lift = real precision / placebo precision.
         Also the timing null used elsewhere: random window of equal length between mention and data end.
Outputs: data/out/eol_predictions.parquet, eol_summary.csv, eol_cases.md
"""
import json
import os
import sys

import duckdb
import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(__file__))
from cases import url  # noqa: E402
from harness import NOTICES  # noqa: E402

ROOT = os.path.join(os.path.dirname(__file__), "..")
OUT = os.path.join(ROOT, "data", "out")
TEXT = os.path.join(ROOT, "data", "ted", "text.parquet")
EOL = os.path.join(ROOT, "data", "ref", "eol")

# (family, product file, cycle in the file, version regex, family/successor regex for the outcome)
FAM = {
    "windows": r"windows\s*(1[01]|11|server)|microsoft\s*365|\bm365\b|office\s*365|client\s*(computer|device)s?",
    "winserver": r"windows\s*server|microsoft\s*server|server\s*licen[cs]",
    "sqlserver": r"sql\s*server|ms\s*sql|mssql",
    "exchange": r"exchange|microsoft\s*365|office\s*365|\bm365\b|e-?mail\s*(system|platform|service)",
    "office": r"\boffice\b|microsoft\s*365|office\s*365|\bm365\b",
    "vmware": r"vmware|vsphere|esxi|virtuali[sz]|hyper-?v|proxmox|nutanix|hyperconverged",
    "linux": r"red\s*hat|\brhel\b|centos|linux|almalinux|rocky\s*linux|suse",
    "oracle": r"oracle",
}
VERS = [
    ("windows", "windows", "7-sp1", r"windows\s*7\b"),
    ("windows", "windows", "10-22h2", r"windows\s*10\b"),
    ("winserver", "windows-server", "2008-r2-sp1", r"windows\s*server\s*2008"),
    ("winserver", "windows-server", "2012-r2", r"windows\s*server\s*2012"),
    ("sqlserver", "mssqlserver", "10.50-sp3", r"sql\s*server\s*2008"),
    ("sqlserver", "mssqlserver", "11.0-sp4", r"sql\s*server\s*2012"),
    ("sqlserver", "mssqlserver", "12.0-sp3", r"sql\s*server\s*2014"),
    ("exchange", "exchange", "2010", r"exchange\s*(server\s*)?2010"),
    ("exchange", "exchange", "2013", r"exchange\s*(server\s*)?2013"),
    ("exchange", "exchange", "2016", r"exchange\s*(server\s*)?201[69]"),
    ("office", "office", "2010", r"office\s*2010"),
    ("office", "office", "2013", r"office\s*2013"),
    ("office", "office", "2016", r"office\s*201[69]"),
    ("vmware", "vmware-esxi", "6.0", r"(esxi|vsphere|vmware)\s*6\.0"),
    ("vmware", "vmware-esxi", "6.7", r"(esxi|vsphere|vmware)\s*6\.[57]"),
    ("vmware", "vmware-esxi", "7.0", r"(esxi|vsphere|vmware)\s*7(\.0)?\b"),
    ("linux", "centos", "8", r"centos\s*8\b"),
    ("linux", "centos", "7", r"centos\s*7\b"),
    ("linux", "rhel", "7", r"(red\s*hat( enterprise linux)?|rhel)\s*7\b"),
    ("oracle", "oracle-database", "12.2", r"oracle\s*(database\s*)?12"),
    ("oracle", "oracle-database", "11.2", r"oracle\s*(database\s*)?11"),
]
K = 20


def eol_date(fname, cycle):
    d = json.load(open(os.path.join(EOL, f"{fname}.json"), encoding="utf-8"))
    rel = d if isinstance(d, list) else (d.get("result") or {}).get("releases", [])  # API v0 list or v1 object
    for r in rel:
        if (r.get("cycle") or r.get("name")) == cycle:
            return pd.Timestamp(r.get("eol") or r.get("eolFrom"))
    raise KeyError((fname, cycle))


def main():
    V = pd.DataFrame(VERS, columns=["family", "file", "cycle", "rx"])
    V["eol"] = [eol_date(f, c) for f, c in zip(V.file, V.cycle)]
    V["product"] = V.file + " " + V.cycle
    print(V[["product", "eol"]].to_string(index=False), flush=True)
    con = duckdb.connect()
    con.execute(f"SET memory_limit='{os.environ.get('DUCK_MEM', '150GB')}'; SET threads=32")
    con.execute(f"""CREATE TABLE t AS SELECT n.pub_no, n.buyer_key, n.buyer_name, n.buyer_country, n.pub_date,
                      n.form_type::VARCHAR AS form_type, n.procedure_id,
                      lower(coalesce(x.title, '') || ' ' || coalesce(x.description, '')) AS txt, x.title
                    FROM read_parquet('{NOTICES}') n JOIN read_parquet('{TEXT}') x USING (pub_no)
                    WHERE n.buyer_key IS NOT NULL""")
    data_end = con.execute("SELECT max(pub_date) FROM t").fetchone()[0]
    sigs = []
    for v in V.itertuples():
        s = con.execute(f"""SELECT buyer_key, any_value(buyer_name) buyer_name, any_value(buyer_country) buyer_country,
                              min(pub_date) AS mention_date, arg_min(pub_no, pub_date) AS source_pub_no,
                              arg_min(procedure_id, pub_date) AS source_procedure_id, arg_min(title, pub_date) AS source_title,
                              arg_min(regexp_extract(txt, '.{{0,90}}{v.rx}.{{0,90}}'), pub_date) AS snippet
                            FROM t WHERE regexp_matches(txt, '{v.rx}') AND pub_date <= DATE '{v.eol:%Y-%m-%d}' - INTERVAL 6 MONTH
                            GROUP BY buyer_key""").df()
        s["family"], s["product"], s["eol"] = v.family, v.product, v.eol
        sigs.append(s)
    S = pd.concat(sigs, ignore_index=True)
    S["window_start"] = S.eol - pd.DateOffset(months=18)
    S["window_end"] = S.eol + pd.DateOffset(months=12)
    S["alert_date"] = S[["mention_date", "window_start"]].max(axis=1)
    print(f"{len(S):,} buyer x version predictions from {S.buyer_key.nunique():,} buyers", flush=True)
    # all later family-matching calls per prediction
    con.register("s", S[["buyer_key", "family", "product", "mention_date", "source_procedure_id"]])
    fams = pd.DataFrame({"family": list(FAM), "frx": list(FAM.values())})
    con.register("fams", fams)
    M = con.execute("""
      SELECT s.buyer_key, s.product, t.pub_no, t.pub_date, t.title
      FROM s JOIN fams USING (family) JOIN t ON t.buyer_key = s.buyer_key AND t.form_type = 'competition'
       AND t.pub_date > s.mention_date
       AND (s.source_procedure_id IS NULL OR t.procedure_id IS NULL OR t.procedure_id <> s.source_procedure_id)
       AND regexp_matches(t.txt, fams.frx)""").df().sort_values("pub_date")
    G = {k: g for k, g in M.groupby(["buyer_key", "product"])}
    end_d = pd.Timestamp(data_end)
    eols = V.eol.values
    rng = np.random.default_rng(11)
    rows = []
    for r in S.itertuples():
        g = G.get((r.buyer_key, r.product))
        d = g.pub_date.values if g is not None else np.array([], dtype="datetime64[ns]")
        inwin = (d >= np.datetime64(r.window_start)) & (d <= np.datetime64(r.window_end))
        hit = g[inwin].iloc[0] if inwin.any() else None
        # placebo: another version's EOL date, same window shape, must be observable and after the mention
        ph, pn = 0, 0
        for e in rng.choice(eols, K):
            e = pd.Timestamp(e)
            if e == r.eol:
                continue
            ws, we = max(e - pd.DateOffset(months=18), r.mention_date), e + pd.DateOffset(months=12)
            if we > end_d or we <= r.mention_date:
                continue
            pn += 1
            ph += bool(((d >= np.datetime64(ws)) & (d <= np.datetime64(we))).any())
        rows.append(dict(hit=hit is not None, hit_pub_no=None if hit is None else hit.pub_no,
                         hit_date=pd.NaT if hit is None else hit.pub_date, hit_title=None if hit is None else hit.title,
                         placebo_rate=ph / pn if pn else np.nan, n_family_calls=len(d)))
    P = pd.concat([S.reset_index(drop=True), pd.DataFrame(rows)], axis=1)
    P["observable"] = P.window_end <= end_d
    P["warning_days"] = (P.hit_date - P.alert_date).dt.days
    con.register("h", P[P.hit][["buyer_key", "hit_date", "product"]])
    pins = con.execute("""SELECT h.buyer_key, h.product, min(t.pub_date) pin_date FROM h JOIN t ON t.buyer_key = h.buyer_key
                          AND t.form_type IN ('planning', 'consultation') AND t.pub_date < h.hit_date
                          AND t.pub_date >= h.hit_date - INTERVAL 730 DAY GROUP BY 1, 2""").df()
    P = P.merge(pins, on=["buyer_key", "product"], how="left")
    P.to_parquet(os.path.join(OUT, "eol_predictions.parquet"), index=False)
    O = P[P.observable]

    def summ(x):
        sub = x[x.placebo_rate.notna()]
        return pd.Series(dict(predictions=len(x), buyers=x.buyer_key.nunique(), hits=int(x.hit.sum()), precision=x.hit.mean(),
                              placebo_subset=len(sub), real_on_subset=sub.hit.mean(), placebo_precision=sub.placebo_rate.mean(),
                              median_warning_days=x.loc[x.hit, "warning_days"].median(),
                              hits_without_any_pin=int((x.hit & x.pin_date.isna()).sum())))
    T = pd.concat([O.groupby("product").apply(summ), summ(O).to_frame("ALL").T])
    T["placebo_lift"] = T.real_on_subset / T.placebo_precision
    T.to_csv(os.path.join(OUT, "eol_summary.csv"))
    pd.set_option("display.width", 250)
    print(T.round(3).to_string())
    C = O[O.hit & O.pin_date.isna()].sort_values("warning_days", ascending=False).drop_duplicates("buyer_key")
    C = C.groupby("product", group_keys=False).head(3)
    L = ["# R8 software end-of-life cases (observable windows, no PIN before the call)", ""]
    for r in C.itertuples():
        L += [f"## {r.buyer_name} ({r.buyer_country}): {r.product}, end of support {r.eol:%Y-%m-%d}",
              f"- {r.mention_date:%Y-%m-%d}: the buyer's own notice [{r.source_pub_no}]({url(r.source_pub_no)}) "
              f"\"{str(r.source_title)[:120]}\" says: \"...{str(r.snippet).strip()[:200]}...\"",
              f"- Alert (simulated) {r.alert_date:%Y-%m-%d}; window {r.window_start:%Y-%m-%d} to {r.window_end:%Y-%m-%d}",
              f"- Call {r.hit_date:%Y-%m-%d} ({r.warning_days} days after the alert): \"{str(r.hit_title)[:150]}\" "
              f"[{r.hit_pub_no}]({url(r.hit_pub_no)})", ""]
    open(os.path.join(OUT, "eol_cases.md"), "w", encoding="utf-8").write("\n".join(L))


if __name__ == "__main__":
    main()
