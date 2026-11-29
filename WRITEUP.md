# Foretender: which public signals actually see a tender coming

We tested whether contract-expiry alerts give real foresight. Under broad category matching they barely beat
chance: 57.8% of expiry alerts were followed by a call in the same CPV class, but a window of the same length
placed at random after the signal caught one 57.2% of the time. Big buyers tender everything all the time.

So we asked a narrower question: which signals predict the **specific** purchase (same buyer, same object), early
enough for a supplier to act? Dates the buyer writes down itself beat a placebo that already knows the buyer and the
object by 1.34×, and contract end dates by 1.09-1.14×. Failed procedures beat a random-timing null by 1.40× but give
weeks, not months. Mined purchase cascades and software end-of-life dates looked promising and failed the same test.

Everything below comes from explicit rules over public TED notices (5.97M notices, 2018 to 2026-11-27),
scored out of sample. Code and every number: <https://github.com/FrankPonce/foretender>.

## Three verified cases

Each case was checked by reading both notices in full. "Alert" is the date our frozen rule would have raised the
alert (simulated: the rule was fixed before the test period, and all its inputs were public by that date).

### 1. The buyer wrote the date down: Arrasate-Mondragón urban buses (rule R2)

| | |
|---|---|
| Evidence | Call [069359-2021](https://ted.europa.eu/en/notice/-/detail/069359-2021), published 2021-02-10, "Servicio público de transporte urbano de viajeros en autobús". Its "estimated timing for further notices" field says: "Año 2026." |
| Rule | R2, buyer-declared recurrence: a year-only date gives the window July of the year before to December of that year |
| Prediction | Ayuntamiento de Arrasate-Mondragón, urban bus service (CPV 60112000), 2025-07-01 to 2026-12-31 |
| Alert | 2025-07-01 |
| Actual | [721932-2026](https://ted.europa.eu/en/notice/-/detail/721932-2026), 2026-10-19, "Servicio público de transporte urbano de viajeros en autobús de Arrasate". Estimated value rose from €3.4M to €10.5M |
| Warning | 475 days after the alert, 5.7 years after the evidence. No PIN or market consultation was published before the call |

### 2. The contract said when it ends: Komunala Sevnica insurance (rule R1)

| | |
|---|---|
| Evidence | Award [647235-2021](https://ted.europa.eu/en/notice/-/detail/647235-2021), 2021-12-17: "Zavarovanje premoženja, vozil in odgovornosti v obdobju od 1.1.2022 do 31.12.2026" (property, vehicle and liability insurance, 2022-2026), contract end 2026-12-31 (BT-537), one bid |
| Rule | R1, contract clock: window from 15 months before the end to 2 months after |
| Prediction | JP Komunala d.o.o. Sevnica, insurance (CPV 66510000), 2025-09-30 to 2027-03-02 |
| Alert | 2025-09-30 |
| Actual | [700497-2026](https://ted.europa.eu/en/notice/-/detail/700497-2026), 2026-10-12, the same cover "v obdobju od 1.1.2027 do 31.12.2031" |
| Warning | 377 days after the alert. No PIN before the call |

The same pattern holds for La Biennale di Venezia's café "All'ombra del leone" (award [667677-2021](https://ted.europa.eu/en/notice/-/detail/667677-2021) for 2022-2026, one bid; the 2027-2031 call [718499-2026](https://ted.europa.eu/en/notice/-/detail/718499-2026) came on 2026-10-16).

### 3. Two independent signals agree: Konstant Net electricity grid works (R1 + R2)

| | |
|---|---|
| Evidence A | Call [449212-2018](https://ted.europa.eu/en/notice/-/detail/449212-2018), 2018-10-13, "Anlæg, drift og vedligehold af elforsyningsnet" (build, operate and maintain the electricity grid). Further notices expected: "1.2.2026" |
| Evidence B | Award [225703-2019](https://ted.europa.eu/en/notice/-/detail/225703-2019), 2019-05-15, with the 90-month duration stated in the call: the contract ends 2026-11-01 |
| Prediction | KONSTANT Net A/S, grid construction and maintenance (CPV 45232000), from 2025-07-01 (R2) and 2025-08-01 (R1) |
| Actual | [4503-2026](https://ted.europa.eu/en/notice/-/detail/4503-2026), 2026-01-06, the same scope in near-identical wording, estimated value 1.63 billion (2018: 450 million) |
| Warning | 189 days after the first alert. No PIN before the call |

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
| R0 PIN (what alert services already see) | 16,388 | 52.6% | 49.6% | 1.06× | 30.3% | 7,544 | 37 | n/a |
| R2 buyer-declared recurrence | 5,797 | 12.4% | 8.8% | **1.34×** | 7.5% | 630 | 97 | 91% |
| R1 contract clock (expiry reminder) | 26,788 | 28.3% | 26.0% | 1.09× | 27.4% | 6,363 | 90 | 82% |
| R1 with a single bid at the last award | 8,570 | 23.1% | 20.5% | 1.14× | 22.3% | 1,683 | 102 | 87% |
| R3 all lots failed, relaunch | 24,012 | 45.9% | n/a | n/a | 32.7% | 9,421 | 29 | 84% |
| R4a contract extension | 2,555 | 20.0% | n/a | n/a | 22.1% | 273 | 165 | 82% |
| R4b other modification | 20,166 | 19.0% | n/a | n/a | 18.9% | 1,757 | 97 | 70% |

Placebo precision is measured on the alerts whose borrowed window also closes inside the data (over 97% of them for every rule), and the lift compares real and placebo precision on that same subset. Calibration-period placebo lifts are higher: R2 1.43×, R1 1.16-1.18×.

How to read it:

* **PINs are the most precise signal, but their stated dates are no sharper than a shuffled date** (1.06×). A PIN tells
  you that a purchase is coming, not when.
* **Buyer-declared dates (R2) carry the most timing information** (1.34× over placebo), and 91% of the calls they caught
  never had a PIN. This is demand the usual early-warning channel did not show.
* **The contract clock adds modest timing information** (1.09-1.14×) but catches 6,363 distinct calls, 82% of them
  without a PIN, with a median 90 days of warning after the window opens (and the end date was public years earlier).
* **Failed procedures are relaunched quickly.** The median warning is 29 days and many relaunches appear the next day,
  so this alert mostly helps bid teams who already prepared for the first round.
* **Precision is far from 100% even for the cleanest expiry alerts.** Of 456 test alerts with an explicit end date and
  a contract period in the title, 34% were followed by the same-object call inside the window. Renewals, extensions,
  frameworks, retitled calls and below-threshold re-tenders all leave TED silent.

### What the rules add to PIN alerts

A tender alert service that watches PINs and market consultations would have caught 7,713 distinct same-object calls on
the test period. The other rules caught 23,030, of which only 673 overlap with the PIN alerts.

| Rules | Distinct calls caught | Not caught by the PIN rule | With no PIN at all | Median warning |
|---|---:|---:|---:|---:|
| R0 PIN baseline | 7,713 | n/a | n/a | 37 days |
| R1 contract clock | 7,960 | 7,681 | 6,631 | 91 days |
| R2 declared recurrence | 630 | 619 | 595 | 97 days |
| R3 failed procedure | 14,235 | 13,904 | 12,290 | 38 days |
| R4 modification | 1,952 | 1,822 | 1,420 | 105 days |
| R1-R4 together | 23,030 | 22,357 | 19,469 | 56 days |

These come at a price in precision (the table above), so a user picks rules by what a false alert costs them.

### The confidence tier

We searched for a 99% tier the strict way. Every conjunction of up to three explicit facts (rule, explicit end date,
single bid, renewal stated, contract period in the title, the buyer's history with this object and class, CPV division,
country, another rule agreeing) was scored on calibration alerts only. A conjunction was kept if its precision was at least
99% and the lower end of its 95% confidence interval at least 98.5%. The kept set was then frozen and applied once to test.

* **Buyer tenders in this CPV class inside the window.** One conjunction passed: *a contract modification notice (R4b), and
  the buyer published 8 or more calls in the class in the previous 3 years, in the Netherlands*: 99.5% on 767 calibration
  alerts. **On test it held at 96.2% (279 of 290 alerts; 95% interval from 93.3%).** We report 96%, not 99%. With the
  signal facts removed (buyer history, CPV and country only), no conjunction reached 99% even on calibration.
* **The specific purchase.** No conjunction reached 95% on calibration. The best, *the buyer tendered this same object 3 or
  more times before, medical equipment (CPV 33), Czechia*, reached 94.3% on 2,279 calibration alerts. Same-object
  re-tenders are often extended, retitled or moved off TED, so near-certainty is not available at this level.

The additive scorecard (buyer × CPV class × half-year, points per explicit signal) on test half-years: the top band
(60-80 points) reached 89.5% on 1,664 units. At equal coverage, adding the signals to the buyer's history raises precision
at the top: 93.3% vs 88.7% for the 300 highest-scored units and 93.3% vs 88.3% for the top 1,000. Below the top 3,000
units history alone does as well.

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

TBD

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
