# Foretender demo plan

Viran judges the write-up, not the tooling, so the demo has one job: let a judge check a prediction with their own eyes in
under a minute, and see that the method is honest. Everything below runs from precomputed JSON in `data/out/`, as a static
site (Cloudflare Pages or GitHub Pages). No backend and no login.

## The one screen that matters: the evidence card

A judge opens a case and sees one horizontal timeline, left to right:

```
2021-02-10            2025-07-01                    2026-10-19
 ○ evidence public ─── ● alert fires ════ window ════ ■ tender published
 "Año 2026"            R2 declared recurrence           721932-2026
```

Under the timeline, four short panels, each with a link to the TED notice:

| Panel | Content | Example (Sevnica) |
|---|---|---|
| Stated | What the buyer wrote, quoted | "v obdobju od 1.1.2022 do 31.12.2026", end date 2026-12-31 (BT-537), 1 bid |
| Inferred | What the rule concludes | the same cover will be re-tendered between 2025-09-30 and 2027-03-02 |
| Unknown | What the notices do not say | whether the buyer will renew informally, change scope, or split lots |
| Would invalidate it | What to watch for | an extension notice (window moves), a renewal option exercised, the service dropped (withdraw) |

Two controls under the card, both cheap to build and both straight from the review feedback:

1. **"What if?" toggles.** *Extension exercised* moves the window right by the extension length. *Service discontinued*
   greys the card out as withdrawn. The point is that the inference can be challenged and revised.
2. **Placebo switch.** Flip it and the same card shows the window borrowed from another alert (same buyer, same object,
   same length, wrong timing). The tender dot falls outside it. A small counter shows the rule's real vs placebo hit rate.

## Screen 2: the supplier inbox

A filter row (country, CPV division, minimum value, rule) and a ranked list of live alerts, each a one-line evidence
sentence with the window and a "why" chip (declared date, contract end, final term, bridging extension). Clicking a row
opens its evidence card. Preset: "Municipal insurance (EU)" so the Sevnica playbook has an inbox to live in.

Show the cost of an alert honestly at the top of the list: "28% of contract-end alerts became the same tender inside
its window on the test period; expect to review 3 to 4 alerts per real lead".

## Screen 3: the scoreboard (one chart, one table)

The real-vs-placebo dumbbell chart (`docs/fig_placebo.svg`), the PIN-vs-rules table (calls caught that PIN alerts never
flagged), and the failures listed next to the successes: cascades, software end of life, LLM document reader.

## The 60-second video (if there is a demo slot or a video link)

1. 0-10 s: "Suppliers see a tender with 30 days to bid. We tried to see it a year earlier, and tested it honestly."
2. 10-30 s: open the Arrasate card. Evidence 2021, alert 2025-07, tender 2026-10. Click both TED links.
3. 30-45 s: flip the placebo switch; the tender falls outside. Show 1.34× for buyer-declared dates.
4. 45-60 s: the inbox filtered to one supplier profile; "what if extension" moves a window. End on the repo URL.

## Build order (each step is usable on its own)

1. Export `cases.json` (the three verified cases plus the Biennale and two failures) and `alerts.json` (top live alerts)
   from `data/out/` with a small script.
2. Static evidence card page with the timeline in SVG (reuse the colours from `src/make_figures.py`).
3. Placebo switch and what-if toggles (pure front-end date arithmetic).
4. Inbox list with filters.
5. Record the video from the deployed page.

## What not to build

A map, a login, an LLM chat box, or a live TED scraper. None of them helps a judge verify a prediction, and each adds a
way for the demo to break.
