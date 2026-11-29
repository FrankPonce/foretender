# Tender Foresight: win before the tender drops

See a public purchase coming before the call for tender is published, using only explicit rules over
public data. Every flag carries its evidence chain:

> *Notice N, published on date X, said Y, so we expect buyer B to publish a call for CPV class C between D1 and D2.*

Every rule is backtested out of sample against what TED actually published afterwards, and is compared with a
random-timing null, so "big buyers tender everything all the time" can't pass as foresight.

Built for the Viran challenge at PromptHack 05 (Aaltoes). The judges score creativity (new signal sources),
proof (real dated cases) and interpretability (no black box).

## Contents

1. [Quick start](#quick-start)
2. [Data sources](#data-sources)
3. [Pipeline](#pipeline)
4. [Rules](#rules)
5. [Scoring and the null baseline](#scoring-and-the-null-baseline)
6. [Scorecard (top tier)](#scorecard-top-tier)
7. [Results so far](#results-so-far)
8. [Running on CSC (Roihu)](#running-on-csc-roihu)
9. [Repository layout](#repository-layout)
10. [Data, licences and privacy](#data-licences-and-privacy)

## Quick start

Requires Python 3.12 and [uv](https://docs.astral.sh/uv/).

```bash
uv sync

# 1. TED bulk XML -> parquet (one month at a time; eForms 2022-11 onwards, R2.0.9 before that)
uv run python src/ted_xml.py 2024-03            # eForms monthly package
TED_R2=1 uv run python src/ted_xml.py 2019-06   # pre-eForms package
uv run python src/ted_xml.py daily 2026-11 212 231   # current month from daily OJ S issues

# 2. merge all months, resolve buyers
DUCK_MEM=6GB uv run python src/combine.py

# 3. backtest every rule, score, fit the scorecard, write proof cases
SKIP_CASCADE=1 uv run python src/run_backtest.py     # the cascade miner needs ~100 GB RAM, see CSC
```

Outputs land in `data/out/` (gitignored): `summary_{calibration,test}.csv`, `scorecard_*.csv`,
`scored.parquet`, `cases_test.md`, `lead_calibration.csv`, `source_agreement.csv`.

Useful environment variables:

| Variable | Default | Meaning |
|---|---|---|
| `CAL_END` | `2025-05-31` | Calibration/test split: tune on windows ending on or before it, judge on windows starting after it |
| `SKIP_CASCADE` | unset | `1` skips the R5 cascade miner |
| `NO_CACHE` | unset | `1` recomputes rule predictions instead of reading `data/out/cache/` |
| `DUCK_MEM` | `5GB` | DuckDB memory limit for `combine.py` |

## Data sources

| Source | Coverage | Used for | Fetcher |
|---|---|---|---|
| TED bulk XML, eForms | 2022-11 to 2026-11 | calls, awards, PINs, modifications, lot durations, bids, winners | `src/ted_xml.py` |
| TED bulk XML, R2.0.9 (pre-eForms) | 2018-01 to 2023-10 | contracts awarded before eForms that expire in 2024-2027 | `src/ted_r2.py` |
| TED Search API v3 | 3 sample weeks | independent cross-check of the XML parser | `src/fetch_ted.py`, `src/validate_sources.py` |
| Viran starter set (Hugging Face, gated) | 12,850 procedures, 55k documents | tender-document text for the LLM reader (R6) | `huggingface-cli download` |
| UK Find a Tender (OCDS, all stages incl. pipeline notices) | 2021-01 to 2026-11 | out-of-sample country | `src/fetch_fts.py` |
| CPV 2008 vocabulary | | human-readable labels | |
| endoflife.date API | 11 products (Windows, Windows Server, ESXi, RHEL, ...) | software end-of-life deadlines | ad hoc |

The bulk XML parser was checked against the API. On 54,254 notices present in both the API and the bulk XML, the parsed fields agree
100% on dates, CPV, durations, end dates and renewals, and 99.9% on number of bids (`data/out/source_agreement.csv`).

## Pipeline

```
TED monthly tar ─┬─ ted_xml.py (eForms) ─┐
                 └─ ted_r2.py  (R2.0.9) ─┴─ combine.py ── notices.parquet (5.97M notices, 240k buyers)
                                                     └─ text.parquet, buyer_resolution.csv
notices.parquet ── rules.py / cascade.py / doc_rules.py ── predictions (buyer, CPV, window, evidence)
predictions ── harness.py (hit, null, lift, PIN check) ── scorecard.py ── cases.py
```

`combine.py` resolves buyers by national registration ID first, then by a unique normalised name
(`build_tables.norm_name`). Ambiguous names are not merged; every merge is written to `buyer_resolution.csv`.

`harness.py` treats some values as typos: durations over 240 months and dates more than 25 years from publication.
One buyer typed the year 2926.

## Rules

All rules live in `src/rules.py` (R0-R4, R7), `src/cascade.py` (R5) and `src/doc_rules.py` (R6). Each one
emits rows `(buyer, CPV set, signal_date, window_start, window_end, source notice, rule-specific evidence)`.

| ID | Signal | Window | Why it should work |
|---|---|---|---|
| R0a/b | PIN / market consultation (baseline: Viran already sees these) | publication → stated date + 3 m | the buyer announces intent |
| R1a | Contract clock: end = BT-537, or start + BT-36 duration, borrowed from the call of the same procedure if the award omits it | end − 15 m → end + 2 m | an expiring contract has to be re-tendered |
| R1b/c | …and the incumbent is weak: a single bid, or awarded without competition | same | the renewal is contestable |
| R2 | Buyer-declared recurrence (BT-94/95, R2 VI.1): "next notice: Mai 2029", "after 12 months"; multilingual month, quarter and half-year parser | parsed date ± tolerance | the buyer literally says when |
| R3a/b | Failed procedure: all or some lots closed without a winner (BT-142 = `clos-nw`) | 0 → 9 m | the need didn't go away |
| R4a/b | Contract modification / extension | 0 → 12 m | an extension buys time before a new call |
| R5 | Mined demand cascades: after a first A award the same buyer calls for B (works → furniture → IT), with self-controlled lift | mined lag quartiles | finds new angles automatically |
| R6 | LLM document reader: an open model returns *verbatim* quotes about future purchases from tender documents; non-substring quotes are dropped | stated date ± 6 m, else by type | buyers write down what they will buy next |
| R7a/b | Buyer rhythm: the buyer tendered this class at a regular interval once (a) or confirmed twice or more (b) | next expected date ± half-period | institutional calendars repeat |

The lead-time calibration (`src/lead_calibration.py`) measured how long before contract end the re-tender
is published, over 681k expired contracts: median 42 days before the end, IQR from 216 days before
to 4 days after. France and Italy publish about 100 days early; Poland and the Nordics 2-4 weeks early.

## Scoring and the null baseline

Implemented in `src/harness.py`.

* Hit: a call by the same buyer, sharing a 4-digit CPV class, published inside the window, strictly after
  the signal, from a different procedure.
* Strict hit: same buyer, same 5-digit CPV, and title word overlap (Jaccard ≥ 0.25 on words of ≥ 4
  letters). This is "the specific re-tender", not just "something in the class".
* Rare pair: the buyer published ≤ 1 call in this CPV class in the 3 years before the signal. This is where
  foresight has value, and where the null is low.
* Null (timing) baseline: the chance that a window of the same length, placed at random after the signal,
  catches such a call. Lift = precision / null.
* PIN check: did a PIN or market consultation precede the hit? Hits with no PIN are demand that the usual
  early-warning channel never showed.
* Observability: only windows that lie entirely inside the data are scored.
* Split: window parameters are tuned on windows ending on or before `CAL_END` and judged on windows starting after it.

## Scorecard (top tier)

`src/scorecard.py` is an additive points card (logistic regression with points scaled so that +20 points = 2× odds)
over units *buyer × CPV4 × half-year*. It uses only signals public before the half-year starts. Every point
is a readable feature ("has a PIN: +43", "single-bid expiring contract: +7"). It is fitted on calibration
half-years and evaluated on test half-years. The top tier is the lowest score whose calibration precision is
≥ 95%; that threshold is then frozen and reported on test with its coverage.

## Results so far

Preliminary numbers from the run on 2026-11-29 (`data/out/summary_test.csv`, `scorecard_*.csv`). Test
period = windows starting after 2025-05-31. These will be updated by the strict and rare-pair rerun.

| Rule | Test predictions | Precision | Null | Lift | Hits with no PIN |
|---|---:|---:|---:|---:|---:|
| R7b rhythm confirmed | 15,156 | 53.7% | 38.3% | 1.40× | 86% |
| R0a PIN (baseline) | 16,388 | 70.5% | 54.5% | 1.29× | n/a |
| R3a all lots failed | 24,012 | 68.4% | 59.2% | 1.16× | 86% |
| R7a rhythm once | 53,284 | 33.9% | 31.4% | 1.08× | 89% |
| R1a contract expiry | 26,788 | 57.8% | 57.2% | 1.01× | |
| R4b other modification | 20,166 | 64.4% | 64.7% | 1.00× | |

When a hit means any call in the same 4-digit class, big buyers push the null very high, and the contract
clock adds almost no timing information. The strict-hit and rare-pair metrics were added for this reason.

Scorecard on the test half-years (805k units, base rate 16.3%) is well calibrated:

| Points | Units | Precision | Predicted |
|---|---:|---:|---:|
| 60 to 80 | 118 | 93.2% | 90.7% |
| 40 to 60 | 2,186 | 75.5% | 83.0% |
| 20 to 40 | 5,622 | 61.2% | 73.1% |
| 0 to 20 | 21,192 | 57.8% | 56.2% |
| ≤ −40 | 595,979 | 9.1% | 9.6% |

Deadlines outside procurement data also show up. Calls mentioning Windows 10/11 rose from about 5 to 31 per quarter before the
October 2025 end of life. VMware mentions doubled after the Broadcom licensing change in late 2024.

## Running on CSC (Roihu)

See [csc/README.md](csc/README.md). Two jobs:

* `csc/backtest_roihu.sbatch`: the full backtest including the R5 cascade miner (CPU, 200 GB RAM).
* `csc/extract_roihu.sbatch`: the R6 document reader, vLLM serving Qwen2.5-72B-Instruct-AWQ on one GH200.

## Repository layout

| Path | Purpose |
|---|---|
| `src/ted_xml.py` | Streams TED monthly/daily bulk packages and parses eForms into notice and lot parquet |
| `src/ted_r2.py` | Namespace-agnostic parser for TED XML R2.0.9; links awards to calls via `NOTICE_NUMBER_OJ` |
| `src/ted_fields.py` | eForms business-term (BT) XPaths |
| `src/combine.py` | DuckDB merge of all months, text table, buyer resolution |
| `src/compact.py` | Compacts per-month parquet files |
| `src/build_tables.py` | Normaliser for TED Search API JSON; `norm_id` / `norm_name` |
| `src/fetch_ted.py` | TED Search API fetcher (cross-validation only; heavily rate-limited) |
| `src/validate_sources.py` | API vs XML field agreement |
| `src/fetch_fts.py` | UK Find a Tender OCDS fetcher, resumable per month |
| `src/rules.py` | Rules R0-R4, R7 |
| `src/cascade.py` | R5 cascade miner |
| `src/llm_extract.py` | R6 extraction: keyword prefilter, LLM, verbatim-quote check |
| `src/doc_rules.py` | R6 quotes → dated predictions |
| `src/harness.py` | Hit, strict hit, rare pair, null, lift, PIN check |
| `src/lead_calibration.py` | Lead time from contract end to re-tender |
| `src/scorecard.py` | Additive points scorecard and the ≥ 95% tier |
| `src/cases.py` | Dated proof cases (`data/out/cases_test.md`) |
| `src/run_backtest.py` | End-to-end runner with per-rule cache |
| `csc/` | SLURM jobs for CSC Roihu |

## Data, licences and privacy

* TED data: © European Union, reuse under the Commission's reuse policy. UK FTS: Open Government Licence v3.
* The Viran Hugging Face set is gated and licensed for research and hackathon use only. It contains
  procurement officers' names and contact details, so no data is committed (`data/` is gitignored), and
  no personal data appears in outputs or the write-up.
* The LLM is only a reader. Any quote that is not an exact substring of the source document is discarded.
