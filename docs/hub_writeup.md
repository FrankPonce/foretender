PROJECT NAME
Foretender

ONE-LINE PITCH
Meet your next buyer before the tender drops: find upcoming public purchases, see the evidence, and start preparing before publication.

DESCRIPTION
Watch the one-minute film first: https://foretender-phi.vercel.app/media/foretender-film.mp4

The problem: in 2025-26, euro-area buyers published 4,244 tenders worth EUR 31.6bn that our rules saw coming and for which the buyer had published no prior information notice in the two years before. Suppliers heard about them on publication day, with 30 to 35 days to bid.

What we built: Foretender reads every TED notice since 2018 (5.97M, parser checked against the TED API on 54,254 of them) and raises alerts for a specific purchase: this buyer, this object, this window, with the quote and a link to the notice that triggered it. Every rule is explicit; no black box.

How it works, in five steps: read every notice into plain fields -> explicit rules raise alerts -> a strict match checks whether the same buyer later tendered the same object -> a placebo (same buyer and object, timing borrowed from another alert) decides whether a signal's dates carry information -> survivors become alerts with their evidence.

Four findings (retrospective replay: rules set on windows ending by May 2025, scored on what TED published after):

1. The obvious signal is a mirage. Contract-expiry alerts look right, but the placebo does just as well: 28.3% vs 28.1%. Big buyers re-tender constantly.

2. The buyer tells you, in a field 95% leave blank. Only 5.2% of 2.8M calls fill in "next notice expected". It is the only date that beats the placebo (1.36x), and 91% of the tenders it caught had no prior notice.
- Arrasate-Mondragón (ES) wrote "Año 2026" in its 2021 bus tender (069359-2021). Alert July 2025; same service tendered 19 Oct 2026 (721932-2026): 475 days of warning.
- Konstant Net (DK) wrote "1.2.2026" in its 2018 grid works call. Same scope, estimated at DKK 1.63bn, tendered 6 Jan 2026 (4503-2026).

3. Some buyers are clockwork. Twelve short rules built on buyers' own track record (earlier alerts whose windows had closed), chosen at 95% on 2018-2025 data, were right 93.7% of the time on new data: 1,218 of 1,300 alerts, 328 distinct tenders. A narrow, reliable shortlist of routine purchases with about a month's warning, not early discovery.

4. Single bid begets single bid. After a one-bid award, 73% of re-tenders again drew one bid (21% after competitive awards). These markets repeatedly attract little competition: find out why before committing bid resources.
- Komunala Sevnica (SI) insured property and vehicles to 31.12.2026 with one bid (647235-2021). Alert 30 Sep 2025; the 2027-2031 cover was tendered 12 Oct 2026 (700497-2026), 377 days later.

Competitor view: type a supplier's name and see which of its public customers have a re-tender window open or coming, from past award notices crossed with open alerts. Results are candidates to check: expiry-based ones are labelled "recurrence unconfirmed", since an expiring contract may have been a one-off project.

The tuning dial: every rule gives 124,748 test alerts, 35% right, catching 8.9% of all re-tenders; the track-record list is 93.7% right but catches 0.11%. Knobs: which rules fire, renewal status, buyer punctuality, window width.

A test bench, not just one signal: define a rule, compare it with the placebo, inspect its hits and misses. Ideas that failed it:
- Mined "after A, buyers tender B" cascades: no better than chance over 27 settings.
- Software end of life (Windows 10, ESXi 7...): 13.2% vs 12.6% placebo.
- An LLM (Qwen2.5-72B on CSC GH200 GPUs) read 11,448 tender documents and kept 9,415 verbatim forward-looking quotes; mostly boilerplate, no better than chance where we could score it.
- Our first placebo was too generous; a reviewer caught it, and the expiry timing effect disappeared when we fixed it. We report the fixed numbers.

Out-of-sample country: the UK (Find a Tender, never used for tuning) replicates the pattern: contract end dates 1.04x, buyers' own pipeline notices 1.27x (1.41x on rare buyer-object pairs).

Heavy jobs (1.7M scored alerts, rule searches, the LLM reader) ran on CSC's Roihu supercomputer.

SCREENSHOT CAPTIONS
1. Cover: Meet your next buyer before the tender drops.
2. Replay: see only what was public in 2021, then reveal the tender 475 days after the alert.
3. Model: five steps from 5.97M notices to one alert you can check.
4. Competitor view: candidate re-tenders among a competitor's public customers.

LINKS
Site: https://foretender-phi.vercel.app
Film (1 min): https://foretender-phi.vercel.app/media/foretender-film.mp4
Full report: https://foretender-phi.vercel.app/report.html
Repo: https://github.com/FrankPonce/foretender
