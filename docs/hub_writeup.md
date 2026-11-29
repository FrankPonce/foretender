PROJECT NAME
Foretender

ONE-LINE PITCH
See which public contract is coming back, and when, months before the tender drops.

DESCRIPTION
The problem: in 2025-26, euro-area buyers published 4,244 tenders worth EUR 31.6bn (median EUR 0.75M) that our rules saw coming, and for which the buyer had published no prior information notice in the two years before. Suppliers heard about them the day they were published and had 30 to 35 days to bid.

What we built: Foretender reads every TED notice since 2018 (5.97M notices, parser checked against the TED API on 54,254 of them) and raises alerts for a specific purchase: this buyer, this object, this window, each with a link to the notice that triggered it. Every rule is explicit and every alert can be checked by hand.

The story in four findings (test period: windows opening after mid-2025, judged on what TED published after; rules set on earlier data only):

1. The obvious signal is a mirage. Contract-expiry alerts look right, but a placebo (same buyer, same object, same window length, dates borrowed from another alert) does just as well: 28.3% vs 28.1%. Big buyers re-tender constantly, so "something will come" is not foresight.

2. The buyer tells you, in a field 95% leave blank. Only 5.2% of 2.8M calls fill in "next notice expected". It is the only date that beats the placebo (1.36x), and 91% of the tenders it caught had no prior notice.
- Arrasate-Mondragón (ES) wrote "Año 2026" in its 2021 bus tender (069359-2021). Alert 2025-07-01; same service tendered 2026-10-19 (721932-2026).
- Konstant Net (DK) wrote "1.2.2026" in its 2018 grid works call; the award ran to 2026-11-01. Same scope, estimated at 1.63 billion, tendered 2026-01-06 (4503-2026).

3. Some buyers are clockwork. Across 2018-2026, only 75 of 26,126 buyers with 10+ expiring contracts re-tendered the same thing on time at least 90% of the time (Bundesagentur für Arbeit NRW: 3,502 alerts, 92.5%; Amgros DK: 96%). Twelve short rules built on that record, chosen at 95% on 2018-2025 data, were right 93.7% of the time on new data (1,218 of 1,300 alerts) for the exact purchase. That is a pipeline a sales team can staff against. Honest limit: these are routine purchases, the median warning is about a month, and the value is reliability, not timing.

4. Single bid begets single bid. Across 2018-2026, after a one-bid award, 73% of re-tenders again drew one bid and the previous winner won 56% of the time (vs 21% and 32% after competitive awards). A challenger who prepares usually faces only the incumbent.
- Komunala Sevnica (SI) insured property and vehicles "1.1.2022 do 31.12.2026" with a single bid (647235-2021). Alert 2025-09-30, 15 months before the end; the 2027-2031 cover was tendered 2026-10-12 (700497-2026).

How a supplier uses it: an insurer gets the Sevnica alert in September 2025, reads the 2021 documents, asks the buyer about a market consultation, prepares the fleet and property schedule and reinsurance capacity, and lines up a broker. Waiting for publication leaves 30 to 35 days for all of that. Alerts are ranked: final term (no renewals left: 30.5% followed by the same tender vs 13.5% when renewals remain) + punctual buyer + single-bid history = pursue now.

The tuning dial (Viran asked what to tune for fewer false positives or negatives): every rule gives 124,748 test alerts, 35% right, and catches 8.9% of all re-tenders; contract ends with no renewals left are 29% right; the punctual-buyer rule list is 93.7% right but catches 0.1%. Knobs: which rules fire, renewal status, buyer punctuality, window width. The same harness tests any new signal idea against the placebo in about 30 lines of code.

What we tried that failed, and why it matters:
- Mined "after A, buyers tender B" cascades: no better than chance over 27 settings.
- Software end of life (buyers naming Windows 10, ESXi 7...): 13.2% vs 12.6% placebo.
- An LLM (Qwen2.5-72B on CSC GH200 GPUs) read 11,448 tender documents and kept 9,415 verbatim forward-looking quotes; mostly contract boilerplate, no better than chance on alerts we could score.
- Predicting the size of the next contract: we get the direction right 52% of the time (vs 32% for the most common direction) but not the size.
- An earlier version of our placebo was too generous; a reviewer caught it, and the contract-expiry timing effect disappeared when we fixed it. We report the fixed numbers.

How it works: explicit rules over fields buyers publish (contract end dates, declared next-notice dates, failed lots, modifications, the buyer's own track record), a strict same-object match (same buyer, 5-digit CPV, similar title, generic words ignored), and the placebo test. Heavy jobs (1.7M scored alerts, rule searches, the LLM reader) ran on CSC's Roihu supercomputer.

What's next: move the contract clock past stated renewal periods, test a ranked shortlist with a real sales team, and add the UK (Find a Tender) as an out-of-sample country.

SCREENSHOT CAPTIONS
1. docs/fig_cases.png: Three verified cases: evidence public, alert raised, tender published.
2. docs/fig_placebo.png: Only the buyer's own declared date beats the placebo.
3. assets/banner.png: Foretender: explicit rules, every alert with its evidence.

LINKS
Story site: https://foretender-phi.vercel.app
Repo: https://github.com/FrankPonce/foretender
Write-up: https://github.com/FrankPonce/foretender/blob/main/WRITEUP.md
