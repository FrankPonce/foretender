# Foretender: which public signals actually see a tender coming

We tested whether contract-expiry alerts give real foresight. Under broad category matching they barely beat
chance: 57.8% of expiry alerts were followed by a call in the same CPV class, but a window of the same length
placed at random after the signal caught one 57.2% of the time. Big buyers tender everything all the time.

So we asked a narrower question: which signals predict the **specific** purchase (same buyer, same object), early
enough for a supplier to act? Dates the buyer writes down itself beat a placebo that already knows the buyer and the
object by 1.36×. Contract end dates catch thousands of calls nobody else flags, but on the test period their timing is no
sharper than the placebo (1.01×). Failed procedures beat a random-timing null by 1.40× but give
weeks, not months. Mined purchase cascades and software end-of-life dates looked promising and failed the same test.

Everything below comes from explicit rules over public TED notices (5.97M notices, 2018 to 2026-11-27),
scored out of sample. Code and every number: <https://github.com/FrankPonce/foretender>.

**See it:** [the site](https://foretender-phi.vercel.app) (replay a real case, the model, competitor view, results dial,
future alerts) · [the one-minute film](https://foretender-phi.vercel.app/media/foretender-film.mp4) ·
[this report as a page](https://foretender-phi.vercel.app/report.html).

[![Watch the one-minute Foretender film](site/media/film-thumb.jpg)](https://foretender-phi.vercel.app/media/foretender-film.mp4)

*The one-minute film: a tender drops, the 2021 clue in Arrasate's notice, the 475-day timeline, the placebo test and the
competitor view. Voice and score by ElevenLabs; every scene is three.js rendered from code (`reel/`).*

All historical cases are **retrospective replays**: the rules run on data up to the alert date and are scored later
against what TED published. They are not forecasts made at the time.

## How the model works

1. **Read every notice.** TED bulk XML becomes plain fields: buyer, object (CPV), contract end, bids received, and the
   "next notice expected" field most buyers leave blank.
2. **Rules raise alerts.** Plain if-then rules. Each alert names a buyer, an object, a window and the quote that triggered it.
3. **Did it happen?** A hit is a later call by the same buyer, same 5-digit CPV, similar title, inside the window.
4. **Beat the placebo.** Same buyer and object, with the timing borrowed from another alert of the same rule. A signal
   counts only if its real dates do better.
5. **An alert with its evidence.** Buyer, purchase, expected window, the quote and a link to the notice, tuned on the dial
   from a wide net to a narrow shortlist.

## The story in four findings

1. The obvious signal is a mirage. Contract-expiry alerts look right, but a placebo (same buyer, same object, same window length, dates borrowed from another alert) does just as well: 28.3% vs 28.1%. Big buyers re-tender constantly, so "something will come" is not foresight.

2. The buyer tells you, in a field 95% leave blank. Only 5.2% of 2.8M calls fill in "next notice expected". It is the only date that beats the placebo (1.36x), and 91% of the tenders it caught had no prior notice.
- Arrasate-Mondragón (ES) wrote "Año 2026" in its 2021 bus tender (069359-2021). Alert 2025-07-01; same service tendered 2026-10-19 (721932-2026): 475 days after the alert.
- Konstant Net (DK) wrote "1.2.2026" in its 2018 grid works call; the award ran to 2026-11-01. Same scope, estimated at 1.63 billion, tendered 2026-01-06 (4503-2026).

3. Some buyers are clockwork. Across 2018-2026, only 75 of 26,126 buyers with 10+ expiring contracts re-tendered the same thing on time at least 90% of the time (Bundesagentur für Arbeit NRW: 3,502 alerts, 92.5%; Amgros DK: 96%). Twelve short rules built on that record, chosen at 95% on 2018-2025 data, were right 93.7% of the time on new data (1,218 of 1,300 alerts) for the exact purchase. That is a pipeline a sales team can staff against. Honest limit: these are routine purchases, the median warning is about a month, and the value is reliability, not timing.

4. Single bid begets single bid. Across 2018-2026, after a one-bid award, 73% of re-tenders again drew one bid and the previous winner won 56% of the time (vs 21% and 32% after competitive awards). These markets repeatedly attract little competition. That does not
show the incumbent is weak or that entering is attractive: persistent single bidding may reflect barriers to entry, so
investigate why before committing bid resources.
- Komunala Sevnica (SI) insured property and vehicles "1.1.2022 do 31.12.2026" with a single bid (647235-2021). Alert 2025-09-30, 15 months before the contract ends; the 2027-2031 cover was tendered 2026-10-12 (700497-2026), 377 days after the alert.

## Three verified cases

Each case was checked by reading both notices in full. "Alert" is the date the rule would have fired, computed
retrospectively: rule windows were set using calibration data (before mid-2025) only, and every input was public by the
alert date. This is a retrospective test, not a forecast that was published at the time. "No PIN" means we found no prior
information notice or market consultation from the same buyer in the same CPV class in the two years before the call.

### 1. The buyer wrote the date down: Arrasate-Mondragón urban buses (rule R2)

| | |
|---|---|
| Evidence | Call [069359-2021](https://ted.europa.eu/en/notice/-/detail/069359-2021), published 2021-02-10, "Servicio público de transporte urbano de viajeros en autobús". Its "estimated timing for further notices" field says: "Año 2026." |
| Rule | R2, buyer-declared recurrence: a year-only date gives the window July of the year before to December of that year |
| Prediction | Ayuntamiento de Arrasate-Mondragón, urban bus service (CPV 60112000), 2025-07-01 to 2026-12-31 |
| Alert | 2025-07-01 |
| Actual | [721932-2026](https://ted.europa.eu/en/notice/-/detail/721932-2026), 2026-10-19, "Servicio público de transporte urbano de viajeros en autobús de Arrasate". Estimated value rose from €3.4M to €10.5M |
| Warning | 475 days after the alert, 5.7 years after the evidence. No PIN |

### 2. The contract said when it ends: Komunala Sevnica insurance (rule R1)

| | |
|---|---|
| Evidence | Award [647235-2021](https://ted.europa.eu/en/notice/-/detail/647235-2021), 2021-12-17: "Zavarovanje premoženja, vozil in odgovornosti v obdobju od 1.1.2022 do 31.12.2026" (property, vehicle and liability insurance, 2022-2026), contract end 2026-12-31 (BT-537), one bid |
| Rule | R1, contract clock: window from 15 months before the end to 2 months after |
| Prediction | JP Komunala d.o.o. Sevnica, insurance (CPV 66510000), 2025-09-30 to 2027-03-02 |
| Alert | 2025-09-30 |
| Actual | [700497-2026](https://ted.europa.eu/en/notice/-/detail/700497-2026), 2026-10-12, the same cover "v obdobju od 1.1.2027 do 31.12.2031" |
| Warning | 377 days after the alert. No PIN before the call |

**Evidence card: what a judge can challenge.**

| | |
|---|---|
| Stated by the buyer | Cover period "1.1.2022 do 31.12.2026"; contract end 2026-12-31 (BT-537); one bid received |
| Inferred by the rule | The same cover will be tendered between 2025-09-30 and 2027-03-02 |
| Not known from the notices | Whether the award allows a renewal (none is stated), whether the scope will change, whether the buyer will split lots |
| Would move the window | A modification notice extending the contract: the window moves by the extension |
| Would withdraw the alert | A notice that the cover moves to a framework or a group-wide insurance programme |
| Would raise confidence | A market consultation or PIN from Komunala Sevnica in CPV 665 |

The same pattern holds for La Biennale di Venezia's café "All'ombra del leone" (award [667677-2021](https://ted.europa.eu/en/notice/-/detail/667677-2021) for 2022-2026, one bid; the 2027-2031 call [718499-2026](https://ted.europa.eu/en/notice/-/detail/718499-2026) came on 2026-10-16).

### 3. Two signals from the same procurement agree: Konstant Net electricity grid works (R1 + R2)

| | |
|---|---|
| Evidence A | Call [449212-2018](https://ted.europa.eu/en/notice/-/detail/449212-2018), 2018-10-13, "Anlæg, drift og vedligehold af elforsyningsnet" (build, operate and maintain the electricity grid). Further notices expected: "1.2.2026" |
| Evidence B | Award [225703-2019](https://ted.europa.eu/en/notice/-/detail/225703-2019), 2019-05-15, with the 90-month duration stated in the call: the contract ends 2026-11-01 |
| Prediction | KONSTANT Net A/S, grid construction and maintenance (CPV 45232000), from 2025-07-01 (R2) and 2025-08-01 (R1) |
| Actual | [4503-2026](https://ted.europa.eu/en/notice/-/detail/4503-2026), 2026-01-06, the same scope in near-identical wording, estimated value 1.63 billion (2018: 450 million) |
| Warning | 189 days after the first alert. No PIN before the call. The recurrence date and the contract duration come from the same procurement, so they corroborate each other but are not independent evidence |

### What went wrong, and what the rule should do next time

* **Renewal options.** Rennes Métropole's road-salt framework ([469765-2025](https://ted.europa.eu/en/notice/-/detail/469765-2025)) has an end date of 2026-09-01, but the title says "programme 2025 - 2029" and the award allows up to 3 renewals. The stated end is the first period only; no call came in 2026. The contract clock should move the window by the renewal periods when the award states them. On test, contract-clock alerts whose award states renewals were followed by the same-object call 13% of the time, against 25-32% without (calibration: 14-16% against 30-31%).
* **Lookalike matches.** Our strict matcher paired Terna's "Fornitura di strumenti di Digital Trust" (2024) with "Fornitura di prodotti e servizi RedHat" (2026) because both share the words *fornitura*, *servizi* and the CPV class. These are different purchases, and so were Finland's FAIMS aeronautical information system and a later resource management system. The matcher now ignores generic procurement words in 12 languages, all numbers below use it, and every case we publish was read by a person.
* **One-off purchases.** An ex-post evaluation of a 2014-2020 programme (Sachsen) has an end date but will never be re-tendered. The rule cannot tell one-off studies from recurring services yet.

## Results: a fair comparison

Test period: windows starting after 2025-05-31, judged against what TED published up to 2026-11-27. Same outcome for
every rule: a call by the same buyer, same 5-digit CPV, similar title (word overlap ≥ 0.25), different procedure,
inside the window. **Placebo:** same buyer, same object, same window length, but the timing borrowed from another
prediction of the same rule. It answers the question "do this rule's dates carry information?". It is only
informative for rules whose windows depend on dates in the evidence (R0, R1, R2).

| Signal | Alerts | Strict precision | Placebo | Placebo lift | Timing null | Calls caught | Median warning (days) | Hits with no prior PIN |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| R0 PIN (what alert services already see) | 16,388 | 52.6% | 52.6% | 1.00× | 30.3% | 7,544 | 37 | n/a |
| R2 buyer-declared recurrence | 5,797 | 12.4% | 8.7% | **1.36×** | 7.5% | 630 | 97 | 91% |
| R1 contract clock (expiry reminder) | 26,788 | 28.3% | 28.1% | 1.01× | 27.4% | 6,363 | 90 | 82% |
| R1 with a single bid at the last award | 8,570 | 23.1% | 22.8% | 1.02× | 22.3% | 1,683 | 102 | 87% |
| R3 all lots failed, relaunch | 24,012 | 45.9% | n/a | n/a | 32.7% | 9,421 | 29 | 84% |
| R4a contract extension | 2,555 | 20.0% | n/a | n/a | 22.1% | 273 | 165 | 82% |
| R4b other modification | 20,166 | 19.0% | n/a | n/a | 18.9% | 1,757 | 97 | 70% |

Placebo precision is measured on the alerts whose borrowed window also closes inside the data (over 90% of them for every rule), and the lift compares real and placebo precision on that same subset. Calibration-period placebo lifts: R2 1.47×, R1 1.15-1.17×, PIN 1.00×. A reviewer caught that our first placebo also borrowed the other alert's window length; with each alert keeping its own length, the contract clock's test-period lift fell from 1.09× to 1.01×, and R2 held (1.34× to 1.36×).

How to read it:

* **PINs are the most precise signal, but their stated dates are no sharper than a shuffled date** (1.00×). A PIN tells
  you that a purchase is coming, not when.
* **Buyer-declared dates (R2) are the only signal whose timing beats the placebo on both periods** (1.36× on test, 1.47×
  on calibration), and 91% of the calls they caught
  had no PIN from that buyer in that class in the two years before. This is demand the usual early-warning channel did not show.
* **The contract clock's value is coverage, not timing.** On test its windows are no better placed than borrowed ones
  (1.01×; 1.17× on calibration), but it catches 6,363 distinct calls, 82% of them without a PIN, with a median 90 days of
  warning after the window opens. Which alerts to chase depends on renewal status (next section).
* **Failed procedures are relaunched quickly.** The median warning is 29 days and many relaunches appear the next day,
  so this alert mostly helps bid teams who already prepared for the first round.
* **Precision is far from 100% even for the cleanest expiry alerts.** Of 456 test alerts with an explicit end date and
  a contract period in the title, 34% were followed by the same-object call inside the window. Renewals, extensions,
  frameworks, retitled calls and below-threshold re-tenders all leave TED silent.

### What the rules add to PIN alerts

A tender alert service that watches PINs and market consultations would have caught 7,713 distinct same-object calls on
the test period. The other rules caught 23,030, of which only 673 overlap with the PIN alerts.

| Rules | Distinct calls caught | Not caught by the PIN rule | No PIN found (2-year lookback) | Median warning |
|---|---:|---:|---:|---:|
| R0 PIN baseline | 7,713 | n/a | n/a | 37 days |
| R1 contract clock | 7,960 | 7,681 | 6,631 | 91 days |
| R2 declared recurrence | 630 | 619 | 595 | 97 days |
| R3 failed procedure | 14,235 | 13,904 | 12,290 | 38 days |
| R4 modification | 1,952 | 1,822 | 1,420 | 105 days |
| R1-R4 together | 23,030 | 22,357 | 19,469 | 56 days |

These come at a price in precision (the table above), so a user picks rules by what a false alert costs them.

### Is the buyer running out of options?

A stated end date matters more when the buyer cannot simply extend. We split contract-clock alerts by what the award or
call says about renewals, and extension notices by whether their text says they bridge to a replacement procurement
("hasta la adjudicación del nuevo contrato", "proroga tecnica", "bis zur Neuvergabe", ...).

| Group (test period) | Alerts | Same-object call in window | Placebo lift |
|---|---:|---:|---:|
| Contract end, award states 0 renewals (final term) | 5,600 | **30.5%** | 1.01× |
| Contract end, renewals not stated | 25,632 | 28.7% | 1.01× |
| Contract end, renewals available | 4,932 | 13.5% | 1.03× |
| Extension that says it bridges to a new procurement | 21 | 9.5% | n/a |
| Other extensions | 2,534 | 20.0% | n/a |

When the award allows renewals, an expiry alert is right less than half as often, so a supplier should look at final-term
alerts first and wait for the last renewal on the others. The timing inside the window is no sharper in any group. Bridging
extensions are rare in TED and did not lead to faster or more reliable calls in our data.

### What will change in the re-tender: direction first, then size

For the 11,621 test pairs where both the old notice and the new call state a value, we first predict the direction of the
change (up by more than 10%, flat, down by more than 10%) and only then its size. The rules are cells of years between the
two notices × CPV division × whether the old value was an awarded value or an estimate, fitted on calibration pairs; a cell
abstains unless one direction holds in at least 60% of at least 30 calibration pairs.

* **Direction:** the rules give a direction for half the test pairs and are right 65.5% of the time, against 42.4% for
  "always up" on the same pairs. Most of that skill is one fact: an estimate compared with an estimate is usually flat
  (buyers re-use their estimate), while an awarded value compared with the next estimate is usually up, partly because
  the estimate covers the full term and options and the award records what was paid.
* **Size:** the cell's median ratio barely beats "same value as last time" (median error 32% vs 34%; 44.9% vs 44.4% of
  pairs within ±25%).
* **Duration:** 32% of re-tenders keep the same duration, 10% get shorter and 9% longer (the rest do not state both).

So Foretender can tell a supplier whether to expect the same budget, but not yet how much larger a growing contract will
be. Scope changes would need a dated external trigger (a new facility, a fleet purchase) that we did not have time to build.

### The confidence tier

We searched for a 99% tier the strict way. Every conjunction of up to three explicit facts (rule, explicit end date,
single bid, renewal stated, contract period in the title, the buyer's history with this object and class, CPV division,
country, another rule agreeing) was scored on calibration alerts only. A conjunction was kept if its precision was at least
99% and the lower end of its 95% confidence interval at least 98.5%. The kept set was then frozen and applied once to test.

* **Buyer tenders in this CPV class inside the window.** One conjunction passed: *a contract modification notice (R4b), and
  the buyer published 8 or more calls in the class in the previous 3 years, in the Netherlands*: 99.5% on 767 calibration
  alerts. **On test it held at 96.2% (279 of 290 alerts; 95% interval from 93.3%).** We report 96%, not 99%. With the
  signal facts removed (buyer history, CPV and country only), no conjunction reached 99% even on calibration.
* **The specific purchase, with the buyer's track record.** Adding one fact, how often this buyer's earlier alerts were
  followed by the same tender on time (counting only alerts whose windows had closed before the new alert), changes this. A
  greedy rule list chosen to hold 95% on calibration kept 12 short rules (95.1% on 7,900 calibration alerts) and was right
  **93.7% of the time on test (1,218 of 1,300 alerts; 95% interval from 92.2%)**. Chosen at 90% instead, it held 91.2% on
  2,129 test alerts. These are routine purchases by punctual buyers: a placebo window does as well, and the median warning
  is about a month. We did not raise the target further after seeing the test result.
* **The specific purchase, without the track record.** No conjunction reached 95% on calibration. The best, *the buyer tendered this same object 3 or
  more times before, medical equipment (CPV 33), Czechia*, reached 94.3% on 2,279 calibration alerts. Same-object
  re-tenders are often extended, retitled or moved off TED, so near-certainty is not available at this level.

The additive scorecard (buyer × CPV class × half-year, points per explicit signal) on test half-years: the top band
(60-80 points) reached 89.5% on 1,664 units. At equal coverage, adding the signals to the buyer's history raises precision
at the top: 93.3% vs 88.7% for the 300 highest-scored units and 93.3% vs 88.3% for the top 1,000. Below the top 3,000
units history alone does as well.

### The tuning dial: fewer false positives or fewer false negatives

Viran asked what to tune to trade false positives against false negatives. One table answers it. The denominator for
false negatives is every call on the test period (2025-06-01 to 2026-11-27) that re-tenders an object the same buyer had
already tendered in the previous 8 years: 294,195 of 670,727 calls. Precision and "caught" both use the strict match
(same buyer, same 5-digit CPV, similar title).

| Setting (turn the dial down for fewer false alerts) | Alerts | Right | False alerts | Re-tenders caught | Share caught | Median warning |
|---|---:|---:|---:|---:|---:|---:|
| 1. Every rule, including PINs (R0-R4) | 124,748 | 35.1% | 80,975 | 26,241 | 8.9% | 49 days |
| 2. Rules R1-R4, no PINs | 107,765 | 32.5% | 72,794 | 22,689 | 7.7% | 56 days |
| 3. Contract end dates only (R1) | 36,164 | 26.9% | 26,431 | 7,876 | 2.7% | 91 days |
| 4. Contract end, no renewal stated | 31,387 | 29.0% | 22,279 | 7,341 | 2.5% | 88 days |
| 5. 90% rule list (buyer track record) | 2,129 | 91.2% | 187 | 748 | 0.25% | 32 days |
| 6. 95% rule list | 1,300 | 93.7% | 82 | 328 | 0.11% | 34 days |

The knobs, in the order they matter:
1. **Which rules fire.** Rules R1 to R4 add 22,689 caught re-tenders that a PIN feed alone never shows, at the cost of about three false alerts per right one.
2. **Renewal status.** When the award states renewals, expiry alerts are right 13.5% of the time; with no renewals left, 30.5%. Holding back alerts with renewals remaining removes false positives almost for free (setting 4).
3. **The buyer's punctuality.** Restricting to buyers whose earlier alerts came true on time is the strongest false-positive knob: 93.7% right. It cuts recall to a sliver, so it suits a sales team that staffs bids, not a market scan.
4. **Window width.** Wider windows catch more and warn earlier but are less precise. The windows here are set on the calibration period only.

False negatives are worse than false positives for Viran's customers, so a sensible default is setting 2 or 4 for the
discovery feed, with setting 5 or 6 marked as "high confidence" inside it. The same re-tender can be caught by several
alerts, so "caught" counts calls, not alerts.

### A test bench for new signal ideas

Viran said a trustworthy way to test signals beats one proven signal. The strict match plus the placebo is that test
bench, and every result in this write-up came out of it. We put ten signal ideas through it; four held (R2 declared
dates, R3 failed procedures, buyer punctuality, single bid begets single bid) and the rest are listed below as failures.

To test a customer's idea:
1. Write it as a rule that emits rows of (buyer, CPV codes, signal date, window start, window end, evidence text). Twenty to fifty lines of Python; see `src/rules.py`.
2. Run `src/strict_eval.py`. It tunes nothing, scores calibration (windows ending by 2025-05-31) and test separately, and reports the hit rate, the timing null, the placebo with the same buyer, object and window length, warning days, and whether a PIN existed.
3. Accept the idea only if it beats the placebo on both periods. If it only beats the random-timing null, it carries information about *what* but not *when*.

## What did not work

* **Mined demand cascades** ("after buying A, buyers tender B"). Mined on data to mid-2023 with a self-controlled lift
  and fired on later antecedents, across 27 threshold settings the lift over the timing null stayed between 0.95 and
  1.00. The miner re-discovers that big buyers buy everything.
* **Software end of life (R8).** Buyers whose own notices name a version (Windows 10, ESXi 7.0, Exchange 2016, SQL Server 2014,
  CentOS 7, ...) were expected to tender a replacement around the vendor's end-of-support date. 333 buyer × version alerts
  from 283 buyers; 13.2% were followed by a call naming the same product family, against 12.6% when the end-of-support date
  is swapped for another product's. TED notices rarely name versions, and the replacement timing is no sharper than the
  placebo. Aggregate counts do move: calls mentioning Windows 10/11 rose from about 5 to 31 per quarter before the October 2025
  end of support, so the signal exists at market level but not yet at buyer level.
* **An LLM reading tender documents (R6).** Qwen2.5-72B on CSC GH200 GPUs read 11,448 documents from the Viran set and
  returned 9,415 forward-looking quotes, each checked to be an exact substring of its document. They became 8,607 dated
  alerts. Most quotes are contract boilerplate ("the agreement can be valid until 31.5.2028", option clauses), and 97% of
  the windows close in 2027-2028, after our data ends. On the 294 alerts whose windows have closed, 12.9% were followed by
  a call in the same class against a 13.1% timing null. The reader is accurate about what the text says; the text mostly
  does not announce a new purchase.
* **Class-level matching.** At "any call in the same 4-digit CPV class", most rules sit at 1.0-1.4× the timing null.

## Out-of-sample country: the United Kingdom

The UK left TED in 2021, so no UK notice was used to design or tune any rule. We pulled UK Find a Tender (OCDS API,
2021-01 to 2026-11, 70 of 71 months; March 2026 failed to download) and applied the same rules unchanged: 42,707 calls,
28,427 planning and pipeline notices, 67,937 contracts with an end date. Metric: a call by the same buyer in the same
4-digit CPV class inside the window, against the random-timing null (the stricter placebo was not run for the UK).

| UK signal | Alerts | Hit rate | Random-timing null | Lift | Rare buyer × class pairs: lift |
|---|---:|---:|---:|---:|---:|
| Contract end date (UK-R1) | 1,769 | 33.6% | 32.5% | 1.04× | 1.07× (780 alerts) |
| Buyer's own planning / pipeline notice (UK-R0) | 19,579 | 50.1% | 39.4% | **1.27×** | **1.41×** (14,417 alerts) |

The EU finding replicates in a country the rules never saw: a contract end date says little about *when* the next call
comes. Where buyers are required to publish forward plans (UK pipeline notices since February 2025), those plans do
carry timing. For EU suppliers, the nearest equivalent is the 5% of buyers who fill in the "next notice" field.

## Competitor view: candidate re-tenders among a competitor's customers

Type a supplier's name and Foretender lists the public contracts it won whose re-tender window is open or coming:
award notices (exact, normalised winner name; companies only, so no natural persons are published) crossed with the
open alerts (`src/competitor_index.py`, 2,500 suppliers with two or more open alerts). Each row shows the buyer, the
object, the window, the bid count last time and the evidence notice.

These are **candidates to check, not contracts about to reopen**. Expiry-based rows are labelled "recurrence
unconfirmed": an expiring award may have been a one-off project or an office move rather than a recurring purchase.
Rows from a buyer-declared date are labelled as such. No fuzzy entity resolution yet.

## How a supplier uses an alert

Take the Sevnica case from a mid-sized insurer's point of view. On 2025-09-30, fifteen months before the contract ends,
the alert says: Komunala Sevnica's property, vehicle and liability cover (CPV 66510000, last awarded in 2021 for €0.55M to Zavarovalnica Triglav,
which submitted the only bid) ends on 2026-12-31 and should be re-tendered between now and March 2027.

1. **Validate the timetable.** Read the 2021 award and tender documents; call the buyer's procurement contact to ask
   whether a market consultation is planned.
2. **Prepare the bid inputs that take longest.** The fleet and property schedule from the old tender documents, loss history
   requests, reinsurance capacity for the property limit, and references from comparable municipal utilities.
3. **Line up partners.** A broker or a co-insurer if the property limit exceeds the insurer's own appetite.
4. **Influence the specification.** If the buyer runs a consultation, propose lots that a challenger can win.

Waiting for publication on 2026-10-12 would leave only the bid period, which for an EU open procedure can be as short as 30 to 35 days, to do all of this.
The last award drew a single bid, which shows limited observed competition. It does not show that the incumbent is weak.

The same playbook works per rule: R2 alerts go to business development a year out; R1 alerts with a single bid go to
challengers; R3 relaunch alerts go straight to bid teams because the call follows within weeks.

## Method in one paragraph

TED monthly bulk XML (eForms 2022-11 onward and R2.0.9 2018-2023) is parsed into notices and lots, cross-checked against the
TED Search API on 54,254 overlapping notices (100% agreement on dates, CPV, durations, end dates and renewals; 99.9% on bids),
and buyers are resolved by national ID, then by a unique normalised name. Each rule emits (buyer, CPV, window, evidence)
rows. Rules are tuned on windows ending by 2025-05-31 and judged on windows starting after that date, against a timing null
and a placebo. Heavy jobs (the 1.7M-prediction strict evaluation, the cascade sweep, the LLM reader on GH200 GPUs) ran on
CSC's Roihu supercomputer.
