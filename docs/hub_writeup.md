PROJECT NAME
Foretender

ONE-LINE PITCH
Foretender tells a supplier which public contract is coming back, and when, months before the tender is published, using explicit rules over 5.97M EU notices.

DESCRIPTION
The problem: suppliers learn about a public tender on the day it is published and get 30 to 35 days to bid. Prior information notices cover a fraction of purchases, and "contract expiring" alerts mostly fire on big buyers who tender everything all the time. We checked: at category level, 57.8% of expiry alerts were followed by a call, but a randomly placed window caught one 57.2% of the time.

What we built: Foretender reads every TED notice since 2018 (eForms and the older XML, 5.97M notices, parser checked against the TED API on 54,254 notices) and raises dated alerts for a specific purchase: this buyer, this object, this window, with a link to the notice that triggered it.

How it works:
- Every alert comes from an explicit rule over fields the buyer published: the contract end date (BT-537 or start + duration), the buyer's own "next notice expected" date (BT-95, multilingual parser), lots closed without a winner, modifications.
- A hit means the same buyer published a call for the same object (5-digit CPV and a similar title) inside the window. Generic words like "services" or "fornitura" are ignored.
- Every date-driven rule is tested against a placebo: same buyer, same object, same window length, timing borrowed from another alert. Tuned on 2018 to mid-2025, judged on what TED published after.
- Heavy jobs (1.7M scored alerts, a 27-setting cascade sweep, an LLM reading tender documents on GH200 GPUs) ran on CSC's Roihu supercomputer.

Proof, three hand-verified cases (no PIN or consultation from the buyer in that class in the 2 years before any of them; alert dates are computed retrospectively):
- Arrasate-Mondragón (ES) wrote "next notice: Año 2026" in its 2021 bus tender (069359-2021). Alert 2025-07-01; the same bus service was tendered 2026-10-19 (721932-2026).
- Komunala Sevnica (SI) insured property and vehicles "1.1.2022 do 31.12.2026" with a single bid (647235-2021). Alert 2025-09-30; the 2027-2031 cover was tendered 2026-10-12 (700497-2026).
- Konstant Net (DK), two signals from the same procurement: the 2018 grid works call said "1.2.2026" and the award ran to 2026-11-01. The same scope, estimated at 1.63 billion, was tendered 2026-01-06 (4503-2026).

Results on the test period:
- The buyer's own declared dates beat the placebo by 1.36x (1.47x on calibration); 91% of the calls they caught had no PIN in the 2 years before.
- Contract end dates do not beat it on test (1.01x): their value is coverage. They caught 6,363 distinct calls with a median 90 days of warning, and are right 30.5% of the time when the award allows no renewal vs 13.5% when it does.
- PIN dates do not beat it (1.00x): a PIN says a purchase is coming, not when.
- Beyond PIN alerts, the rules caught 22,357 same-object calls the PIN baseline never flagged; for 19,469 we found no PIN in the 2 years before.
- We searched for a 99% tier using calibration data only. It held at 96.2% on 290 test alerts, so we claim 96%. For the exact purchase nothing reached 95%.

What failed, honestly:
- Mined "after A, buyers tender B" cascades: lift 0.95 to 1.00 over 27 settings.
- Software end of life (buyers naming Windows 10, ESXi 7 and so on): 13.2% vs 12.6% placebo.
- An LLM (Qwen2.5-72B on GH200s) read 11,448 tender documents and kept 9,415 verbatim forward-looking quotes; most are contract boilerplate, and on the 294 alerts whose windows have closed it matched the null (12.9% vs 13.1%).
- Renewal options: expiry alerts whose award allows renewals hit 13% vs 25 to 32% without. Rennes Métropole's salt contract "2025 - 2029" had a 2026 end date and 3 renewals; no call came.

How a supplier uses it: an insurer gets the Sevnica alert 15 months before the contract ends, reads the 2021 documents, asks the buyer about a market consultation, prepares the fleet and property schedule and reinsurance capacity, and lines up a broker. Waiting for publication leaves 30 to 35 days for all of that.

What changes in the re-tender, direction first: rules fitted on old pairs call the direction (up, flat, down) for half of 11,621 test pairs and are right 65.5% of the time vs 42.4% for "always up". The size barely beats "same value as last time".

What's next: move the contract clock past stated renewal periods, rank alerts for one supplier profile and test them with a real sales team, and add the UK (Find a Tender) as an out-of-sample country.

SCREENSHOT CAPTIONS
1. docs/fig_cases.png: Three verified cases: evidence public, alert raised, tender published.
2. docs/fig_placebo.png: Do a rule's dates carry information? Real vs placebo hit rate on the test period.
3. assets/banner.png: Foretender: explicit rules, every alert with its evidence.

LINKS
Repo: https://github.com/FrankPonce/foretender
Write-up: https://github.com/FrankPonce/foretender/blob/main/WRITEUP.md
