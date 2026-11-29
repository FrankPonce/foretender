"""Turn scored predictions into human-checkable proof: 'signal public on X -> call published on Y'."""
from __future__ import annotations

import os

import pandas as pd

ROOT = os.path.join(os.path.dirname(__file__), "..")


def url(pub_no):
    return f"https://ted.europa.eu/en/notice/-/detail/{pub_no}"


def pick_cases(S: pd.DataFrame, per_rule=6, split="test", min_value=0) -> pd.DataFrame:
    h = S[(S.split == split) & S.hit].copy()
    h["value"] = h[[c for c in ("total_value", "est_value") if c in h]].max(axis=1)
    h = h[h.value.fillna(0) >= min_value]
    # prefer: no PIN existed (we saw it and the PIN channel didn't), long lead, big value, title overlap
    h["no_pin"] = ~h.pin_before
    h["title_overlap"] = [_overlap(a, b) for a, b in zip(h.get("title", ""), h.hit_title)]
    h = h.sort_values(["no_pin", "title_overlap", "lead_days", "value"], ascending=False)
    out = []
    for rule, g in h.groupby("rule"):
        g = g.drop_duplicates("buyer_key").drop_duplicates("hit_pub_no")
        # spread across countries
        g = g.groupby("buyer_country", group_keys=False).head(2).head(per_rule)
        out.append(g)
    return pd.concat(out) if out else h.head(0)


def _overlap(a, b):
    import re
    ta = set(re.findall(r"\w{4,}", str(a).lower()))
    tb = set(re.findall(r"\w{4,}", str(b).lower()))
    return len(ta & tb) / max(1, min(len(ta), len(tb)))


def write_markdown(cases: pd.DataFrame, path: str, title="Dated cases"):
    lines = [f"# {title}", ""]
    for rule, g in cases.groupby("rule"):
        lines += [f"## {rule}", ""]
        for r in g.itertuples():
            pin = (f"PIN/consultation on {r.pin_date:%Y-%m-%d} ({int(r.days_before_pin)} days after our signal)"
                   if r.pin_before else "**no PIN or market consultation was ever published**")
            lines += [
                f"### {r.buyer_name} ({r.buyer_country})",
                f"- **Signal public {r.signal_date:%Y-%m-%d}**: {r.evidence}  ",
                f"  [{r.source_pub_no}]({url(r.source_pub_no)})",
                f"- **Predicted window**: {r.window_start:%Y-%m-%d} → {r.window_end:%Y-%m-%d}",
                f"- **Call published {r.hit_date:%Y-%m-%d}** ({int(r.lead_days)} days later): "
                f"\"{str(r.hit_title)[:140]}\" [{r.hit_pub_no}]({url(r.hit_pub_no)})",
                f"- {pin}",
                f"- Random-timing baseline for this buyer and CPV class: {r.null_rate:.0%} chance",
                "",
            ]
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
