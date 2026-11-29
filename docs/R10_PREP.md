# R10: "Who is being paid to write the next tender?" (tested: right direction, not significant)

**Idea.** Before a buyer tenders a building or a road, it hires a planner or a consultant to prepare that tender.
In Germany the planner's notice says so explicitly: the contract covers *Vorbereitung der Vergabe* and
*Mitwirkung bei der Vergabe* (HOAI work phases 6 and 7: preparing and running the works tender). The planner call
is public on date X, and the works tender comes later. So: planner call naming a project on X → expect a works
or supply tender from the same buyer naming the same project after X.

**Signals** (`src/prep/r10_prep.py fetch`, TED Search API, no key). Contract notices from 25 Oct 2023 (eForms, so
the buyer's own title is available) to 27 Nov 2024 (so the 24 months after are observable), in three groups:

| Group | Rule | Calls |
|---|---|---:|
| Planner prepares the tender | full text has "Vorbereitung der Vergabe" or "Mitwirkung bei der Vergabe" | 474 |
| Procurement consultancy | CPV 79418000 | 255 |
| English | full text has "preparation of tender" or "tender preparation" | 68 |

**Explicit rules** (`query`, `summary`):
- **Project words:** words of the buyer's title with 5+ letters. Drop generic and planning vocabulary (multilingual stop list), ordinary English words, and words from the buyer's name. What survives is mostly place and project names: *Herdringen*, *Krützboomweg*, *Hündfelder*.
- **Abstain:** one full-text query per word in the buyer's country, 24 months either side. A word with more than 30 hits is a place or common word and is dropped. If no word is left, the call abstains.
- **Outcome:** a contract notice from the **same buyer** (shares a name word) that names the project and is for **works or supplies** (CPV 03–45, 48), 24 months after the call. Other planning and consultancy lots of the same project are services, tendered alongside, so they don't count.
- **Control:** the same search in the 24 months **before** the call.
- **One project counted once:** a project with several planner calls counts at its first one.
- **Split:** calibration covers calls up to Apr 2024; test covers May–Nov 2024.

**Result** (projects, not calls):

| | Calibration | Test | All | Planner (HOAI 6-7) only |
|---|---:|---:|---:|---:|
| Projects (first call each) | 258 | 273 | 531 | 347 |
| Abstained (no distinctive word) | 179 | 205 | 384 | 244 |
| Scored | 79 | 68 | 147 | 103 |
| Works/supply tender, same buyer, naming the project, **24 m after** | 16.5% | 20.6% | 18.4% | 18.4% |
| Same, **24 m before** (control) | 13.9% | 13.2% | 13.6% | 11.7% |
| Only after (call came first) | 8 | 9 | 17 | 14 |
| Only before (call came late) | 6 | 4 | 10 | 7 |
| Both | 5 | 5 | 10 | 5 |
| Median days from call to first works tender | 264 | 381 | 302 | 325 |
| Sign test, first vs late (one-sided p) | 0.40 | 0.13 | 0.12 | 0.095 |

17 projects where the call came first; read by hand, about 9 are the same project and 8 are false matches.

**Reading.** The direction is right: works tenders naming the project are more common after the planner call
than before it, and the gap is larger in the test half. But the sample is small (147 projects scored, most calls
abstain because German titles are made of common compound words), and the sign test is not significant
(p = 0.12; 0.095 for the planner group alone). We do not claim this as a working signal.

**Cases** (dates from the TED API; each is a different buyer):

| Planner / consultant call (date X) | Works tender naming the project (date Y) | Lead |
|---|---|---:|
| Stadt Arnsberg, [297462-2024](https://ted.europa.eu/en/notice/-/detail/297462-2024), 2024-05-21: engineering for the swimming pool and sports hall of the Heinrich-Knoche-Schule, Herdringen | [156345-2026](https://ted.europa.eu/en/notice/-/detail/156345-2026), 2026-03-06: building works, "Lehrschwimmbecken und Turnhalle Herdringen" | 654 d |
| NRW.URBAN, [774608-2023](https://ted.europa.eu/en/notice/-/detail/774608-2023), 2023-12-21: project management and landscape planning, Krefeld Krützboomweg | [386679-2025](https://ted.europa.eu/en/notice/-/detail/386679-2025), 2025-06-16: earthworks and soil management, Krefeld-Krützboomweg | 543 d |
| Stadtwerke Görlitz, [353730-2024](https://ted.europa.eu/en/notice/-/detail/353730-2024), 2024-06-14: project management consultant for UNITED HEAT (decarbonising Görlitz/Zgorzelec heating) | [760359-2025](https://ted.europa.eu/en/notice/-/detail/760359-2025), 2025-11-17: United Heat, general contractor works | 521 d |
| Biologische Station Zwillbrock, [387582-2024](https://ted.europa.eu/en/notice/-/detail/387582-2024), 2024-07-01: execution planning to rewet the Hündfelder Moor | [525856-2025](https://ted.europa.eu/en/notice/-/detail/525856-2025), 2025-08-11: drainage works, sealing the border ditch in the Hündfelder Moor | 406 d |
| DEGES, [215075-2024](https://ted.europa.eu/en/notice/-/detail/215075-2024), 2024-04-11: safety coordination for the A3/A661 Offenbacher Kreuz bridge replacement | [771760-2024](https://ted.europa.eu/en/notice/-/detail/771760-2024), 2024-12-17: bridge works, A3/A661 Hauptkreuzungsbauwerk | 250 d |

Herdringen in detail (also on the demo site, https://foretender.vercel.app/#herdringen): the works tender had no PIN
before it, and the new building's trade lots followed from 2026-10-21
([727762-2026](https://ted.europa.eu/en/notice/-/detail/727762-2026)). The project was already public earlier: the
first planning call was [731487-2023](https://ted.europa.eu/en/notice/-/detail/731487-2023) on 2023-12-01. The rule
counts the call whose text says the planner prepares the works tender.

**False matches** found by hand among the 17: a Wilhelmshaven school named "Marion-Dönhoff" matched furniture for
Pulheim's school centres; a Munich tram depot planner matched a different depot of the same operator; a Danish
waste-advice framework matched plastic refuse sacks; a shore-power planner matched a green-electricity supply; a
French energy-management consultancy matched a fuel supply. Full text also matches street names in buyer addresses.
These errors occur before and after alike, so they blur the comparison rather than bias it.

**What it is good for:** a supplier gets a named project, a buyer and a likely works tender around a year ahead,
with the planner's own notice as evidence (and the planner is a person to talk to). As a ranked alert it would
need the same-buyer and project-word rules tightened and a bigger sample (older notices have no buyer title in the
API, which is why this test starts in Oct 2023).

    python src/prep/r10_prep.py fetch && python src/prep/r10_prep.py query && python src/prep/r10_prep.py summary

## Side check: "what this contract does NOT buy" (feasibility only)

Calls that say part of the scope is bought separately are common (2024 TED notices: "marché séparé" 294, "separat /
gesondert ausgeschrieben" 204, "separate tender / procurement" 120). Most are trade lots of one project that are
tendered within days of each other (a Mülheim school's HVAC and sanitary lots on the same day; Dublin's Adamstown
school, then its electrical and mechanical lots the next day), so they give no warning.
One dated case with real lead:
[502882-2024](https://ted.europa.eu/en/notice/-/detail/502882-2024) (Ireland, Department of Education, 2024-08-22):
"Reserved Specialists to be procured separately ... Mechanical Services and Electrical Services"; then
[592748-2024](https://ted.europa.eu/en/notice/-/detail/592748-2024) and
[593575-2024](https://ted.europa.eu/en/notice/-/detail/593575-2024) on 2024-10-02: 41 days. This is how the
department always tenders schools, so the buyer's own rhythm would catch it too. Not pursued further.
