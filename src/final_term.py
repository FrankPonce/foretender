"""Is the buyer running out of ways to continue the current arrangement?

Contract-clock alerts (R1) are split by what the award / call says about renewals:
  renewals_available  max renewals > 0, or renewal text present      -> the stated end is often only the first period
  final_term          renewals explicitly 0 and no renewal text       -> the stated end is the last permitted end
  not_stated          nothing about renewals                          -> abstain from a claim
Extension alerts (R4a) are split by whether the modification text says the extension bridges to a replacement
procurement ("until the new procurement", "bis zur Neuvergabe", "hasta la adjudicación del nuevo contrato", ...).
Same strict outcome and placebo as strict_eval for every group. Output: data/out/final_term.csv
"""
import os
import re
import sys

import duckdb
import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(__file__))
from harness import NOTICES  # noqa: E402

OUT = os.path.join(os.path.dirname(__file__), "..", "data", "out")
BRIDGE = re.compile("|".join([
    r"new (?:procurement|tender|contract|call for tenders)", r"until (?:the )?(?:award|conclusion|start) of (?:a |the )?new",
    r"pending (?:the )?(?:new|re-?)(?:procurement|tender)", r"re-?procurement", r"continuity of (?:the )?service",
    r"neu(?:e|en|er)? (?:ausschreibung|vergabe|vertrag)", r"neuvergabe", r"bis zum abschluss", r"überbrück", r"weiterführung",
    r"nouve(?:au|lle) (?:marché|procédure|consultation|contrat)", r"continuité (?:du|de) service", r"dans l'attente",
    r"nuev[oa] (?:licitación|contrato|procedimiento|expediente)", r"hasta la (?:adjudicación|formalización)", r"continuidad del servicio",
    r"nuov[oa] (?:gara|affidamento|procedura|contratto)", r"nelle more", r"continuità del servizio", r"proroga tecnica",
    r"now(?:e|ego) (?:postępowani|umow)", r"do czasu (?:zawarcia|rozstrzygnięcia)", r"ciągłości",
    r"ny upphandling", r"nytt avtal", r"uusi kilpailutus", r"uuden hankinnan", r"nieuwe aanbesteding", r"ny udbud", r"nova contratação",
]), re.I)


def main():
    P = pd.read_parquet(os.path.join(OUT, "strict_scored.parquet"),
                        columns=["pred_id", "split", "rule", "source_pub_no", "evidence", "strict_hit", "placebo_rate",
                                 "warning_days"])
    P = P[P.rule.str.startswith(("R1", "R4a"))].copy()
    con = duckdb.connect()
    con.execute("SET memory_limit='60GB'")
    con.register("p", P[["source_pub_no"]].drop_duplicates())
    n = con.execute(f"""SELECT n.pub_no AS source_pub_no, n.max_renewals, n.renewal_desc
                        FROM read_parquet('{NOTICES}') n JOIN p ON p.source_pub_no = n.pub_no""").df()
    P = P.merge(n, on="source_pub_no", how="left")
    ren_text = P.evidence.str.contains("renewal", case=False) | P.renewal_desc.fillna("").str.len().gt(3)
    r1 = P.rule.str.startswith("R1")
    P["group"] = None
    P.loc[r1 & ((P.max_renewals > 0) | ren_text), "group"] = "R1 renewals available"
    P.loc[r1 & (P.max_renewals == 0) & ~ren_text, "group"] = "R1 final term (0 renewals stated)"
    P.loc[r1 & P.group.isna(), "group"] = "R1 renewals not stated"
    r4 = P.rule.str.startswith("R4a")
    br = P.evidence.fillna("").str.contains(BRIDGE)
    P.loc[r4 & br, "group"] = "R4a extension bridging to a new procurement"
    P.loc[r4 & ~br, "group"] = "R4a other extension"

    def summ(x):
        sub = x[x.placebo_rate.notna()]
        return pd.Series(dict(alerts=len(x), strict_precision=x.strict_hit.mean(),
                              placebo=sub.placebo_rate.mean(), real_on_subset=sub.strict_hit.mean(),
                              median_warning_days=x.loc[x.strict_hit, "warning_days"].median()))
    T = P.groupby(["split", "group"]).apply(summ)
    T["placebo_lift"] = T.real_on_subset / T.placebo
    T.to_csv(os.path.join(OUT, "final_term.csv"))
    pd.set_option("display.width", 220)
    print(T.round(3).to_string())
    ex = P[(P.split == "test") & (P.group == "R4a extension bridging to a new procurement")]
    print("\nbridging examples:\n" + "\n".join(ex.evidence.str[:260].head(8)))


if __name__ == "__main__":
    main()
