<div align="center">

<img src="assets/banner.svg" alt="Foretender: win before the tender drops. Explicit rules over 5.97M public EU notices, tested against a placebo." width="100%">

<br>

![Status](https://img.shields.io/badge/status-hackathon%20entry%20·%20PromptHack%2005-f2b84b?style=for-the-badge&labelColor=0f1b2d)
![Data](https://img.shields.io/badge/data-5.97M%20TED%20notices%20·%202018–2026-1d4ed8?style=for-the-badge&labelColor=0f1b2d)
![Python](https://img.shields.io/badge/python-3.12%20·%20duckdb%20·%20uv-faf8f3?style=for-the-badge&logo=python&logoColor=f2b84b&labelColor=0f1b2d)
![CSC](https://img.shields.io/badge/compute-CSC%20Roihu%20·%20GH200-c2410c?style=for-the-badge&labelColor=0f1b2d)
![Interpretable](https://img.shields.io/badge/model-explicit%20rules%20·%20no%20black%20box-faf8f3?style=for-the-badge&labelColor=0f1b2d)

[**▶ Site**](https://foretender-phi.vercel.app) · [**🎬 Film (1 min)**](https://foretender-phi.vercel.app/media/foretender-film.mp4) · [**📄 Full report**](https://foretender-phi.vercel.app/report.html) · [**Write-up**](WRITEUP.md) · [**Cases**](#-three-verified-cases) · [**Results**](#-results) · [**Rules**](#-the-rules) · [**What failed**](#-what-did-not-work) · [**Quickstart**](#-quickstart) · [**Repo map**](#%EF%B8%8F-repository-map)

<br><br>

<a href="https://foretender-phi.vercel.app/media/foretender-film.mp4"><img src="site/media/film-thumb.jpg" alt="Watch the one-minute Foretender film" width="720"></a>

<sub>▶ <a href="https://foretender-phi.vercel.app/media/foretender-film.mp4">The one-minute film</a> · three.js scenes rendered from code, ElevenLabs voice and score</sub>

</div>

---

## 🎯 Overview

Foretender reads every public EU procurement notice since 2018 and raises an alert when a buyer is about to tender
something: *this notice, public on date X, says Y, so expect buyer B to publish a call for object C between D1 and D2.*
Every alert links to the notice that triggered it, and every rule is scored on what TED published afterwards.

> *We tested whether contract-expiry alerts actually give foresight. At category level they barely beat chance. So we
> measured which signals predict the specific purchase, early enough to act, better than a placebo that already knows
> the buyer and the object.*

| | |
|---|---|
| **Problem** | Suppliers hear about a public tender when it is published, with 30 to 35 days to bid. Prior information notices exist but cover a fraction of purchases, and generic "contract expiring" alerts mostly fire on buyers who tender all the time anyway. |
| **Goal** | Dated, checkable alerts for specific purchases, built only from explicit rules over public notices, with honest out-of-sample numbers. |
| **The twist** | A placebo test for every date-driven rule: same buyer, same object, same window length, timing borrowed from another alert. Only dates the buyer writes down itself beat it on both periods (1.36× on test). Contract end dates and the dates in prior information notices do not (1.01× and 1.00×): their value is coverage, not timing. |
| **Write-up** | [WRITEUP.md](WRITEUP.md), the hackathon entry |
| **Built for** | The Viran challenge at [PromptHack 05](https://prompthack.aaltoes.com/hackathon-05) by Aaltoes, "Win before the tender drops" |
| **Built by** | [Frank Ponce](https://github.com/FrankPonce) · [frankponce.dev](https://frankponce.dev) |
| **Stack** | Python 3.12 · DuckDB · pandas · lxml (TED eForms and R2.0.9 XML) · scikit-learn (scorecard only) · vLLM + Qwen2.5-72B (document reader) · SLURM on CSC Roihu (x86 CPU nodes, GH200 GPUs) · uv |

### ⏱️ A judge's path (about 2 minutes)

1. Open [the site](https://foretender-phi.vercel.app) and press **Replay a real opportunity**: see only what was public
   in 2021, then reveal the tender (Arrasate's buses, 475 days after the alert). Or watch the
   [one-minute film](https://foretender-phi.vercel.app/media/foretender-film.mp4).
2. **Model**: the five steps from 5.97M notices to one checkable alert, with the placebo as the gate.
3. **Competitors**: click an example supplier to see candidate re-tenders among its public customers.
4. **Results**: switch between "find more" and "prioritise reliable" and watch precision and coverage trade off.
5. The full argument, with failures and a supplier playbook, is in the
   [full report](https://foretender-phi.vercel.app/report.html) ([WRITEUP.md](WRITEUP.md)).

Historical cases are retrospective replays: rules run on data up to the alert date, scored on what TED published later.

## 🔎 Three verified cases

<img src="docs/fig_cases.svg" alt="Timeline of three cases: evidence public, simulated alert, tender published" width="100%">

| Buyer | Evidence (public) | Rule | Alert | Tender published |
|---|---|---|---|---|
| **Ayuntamiento de Arrasate-Mondragón** (ES), urban buses | [069359-2021](https://ted.europa.eu/en/notice/-/detail/069359-2021), 2021-02-10: next notice expected "Año 2026" | R2 | 2025-07-01 | [721932-2026](https://ted.europa.eu/en/notice/-/detail/721932-2026), 2026-10-19, same service |
| **JP Komunala Sevnica** (SI), insurance | [647235-2021](https://ted.europa.eu/en/notice/-/detail/647235-2021), 2021-12-17: cover "1.1.2022 do 31.12.2026", one bid | R1 | 2025-09-30 | [700497-2026](https://ted.europa.eu/en/notice/-/detail/700497-2026), 2026-10-12, cover "1.1.2027 do 31.12.2031" |
| **KONSTANT Net A/S** (DK), grid works | [449212-2018](https://ted.europa.eu/en/notice/-/detail/449212-2018): next notice "1.2.2026"; award [225703-2019](https://ted.europa.eu/en/notice/-/detail/225703-2019): ends 2026-11-01 | R1 + R2 | 2025-07-01 | [4503-2026](https://ted.europa.eu/en/notice/-/detail/4503-2026), 2026-01-06, same scope, estimated value 1.63 billion |

For none of the three calls did we find a prior information notice or market consultation from that buyer in that CPV
class in the two years before. "Alert" is the date the rule would have fired, computed retrospectively with windows set on
pre-mid-2025 data only; every input was public by then.

## 📊 Results

<img src="docs/fig_placebo.svg" alt="Real versus placebo strict precision per rule on the test period" width="100%">

Test period: windows opening after 2025-05-31, judged on TED up to 2026-11-27. A hit is a call by the same buyer, same
5-digit CPV, with a similar title (generic words like *services* or *fornitura* ignored), from another procedure.

| Signal | Test alerts | Hit rate | Placebo lift | Calls caught | Median warning | No prior PIN |
|---|---:|---:|---:|---:|---:|---:|
| **R0** prior information notice (baseline) | 16,388 | 52.6% | 1.00× | 7,544 | 37 days | n/a |
| **R2** buyer-declared next notice | 5,797 | 12.4% | **1.36×** | 630 | 97 days | 91% |
| **R1** contract end date | 26,788 | 28.3% | 1.01× | 6,363 | 90 days | 82% |
| **R1b** contract end, single bid last time | 8,570 | 23.1% | 1.02× | 1,683 | 102 days | 87% |
| **R3** all lots failed, relaunch | 24,012 | 45.9% | n/a ¹ | 9,421 | 29 days | 84% |

¹ R3 windows have a fixed shape, so a placebo cannot differ; against a random-timing null R3 reaches 1.40×.

**The 99% question.** We searched every conjunction of up to three explicit facts for a tier at 99% precision, chosen
on calibration only. One passed (99.5% on 767 alerts) and held at **96.2% on 290 test alerts**, for "buyer tenders in
this CPV class inside the window". We report 96%, not 99%. For the specific purchase, no conjunction reached 95%.

## 📐 The rules

| ID | Signal | Window | Source fields |
|---|---|---|---|
| R0 | Prior information notice or market consultation (baseline) | publication → stated date + 3 months | form type, BT-127 |
| R1 | Contract clock: end date stated, or start + duration | end − 15 months → end + 2 months | BT-537, BT-536 + BT-36 |
| R1b/c | …and a single bid / no competition at the last award | same | BT-759, procedure type |
| R2 | Buyer-declared recurrence: "next notice: Mai 2029", "Año 2026", "after 12 months" (multilingual parser) | parsed date ± tolerance | BT-94, BT-95, R2 VI.1 |
| R3 | Failed procedure: lots closed without a winner | 0 → 9 months | BT-142 |
| R4 | Contract modification or extension | 0 → 12 months | modification notices |
| R5 | Mined demand cascades: after A, the same buyer tenders B | mined lag quartiles | award + call history |
| R6 | LLM document reader: verbatim quotes about future purchases in tender documents | stated date ± 6 months | Viran HF documents |
| R7 | Buyer rhythm: regular intervals between the buyer's calls | next expected ± half period | call history |
| R8 | Software end of life: buyer's notice names a version past its vendor end-of-support date | EOL − 18 → EOL + 12 months | notice text + endoflife.date |

## 🧪 What did not work

* **Mined cascades (R5)**: 27 threshold settings, lift over the timing null between 0.95 and 1.00. The miner
  rediscovers that big buyers buy everything.
* **Software end of life (R8)**: 333 buyer × version alerts, 13.2% hit rate against 12.6% with placebo dates.
* **Renewal options**: contract-clock alerts whose award states renewals hit 13% against 25-32% without. The next
  version should move the window by the renewal periods.
* **Lookalike titles**: "Digital Trust tools" matched "RedHat products" on generic words. We now ignore generic
  procurement words in 12 languages and hand-check every case we publish.

## 🏗️ Architecture

```
TED monthly bulk XML ─┬─ src/ted_xml.py  (eForms, 2022-11 →)      ┐
                      └─ src/ted_r2.py   (R2.0.9, 2018 → 2023-10) ┴─ src/combine.py ─ notices.parquet (5.97M) + text + buyers
notices ─ src/rules.py · cascade.py · eol_rule.py · doc_rules.py ─ alerts (buyer, CPV, window, evidence)
alerts ─ src/harness.py (class hit, timing null) ─ src/strict_eval.py (same-object hit, placebo, warning time)
       ─ src/rulelist.py (99% tier search) · scorecard2.py (points card) · proof_cases.py · live_alerts.py
UK Find a Tender (OCDS) ─ src/fetch_fts.py ─ src/uk_backtest.py   (out-of-sample country)
```

The XML parser was checked against the TED Search API on 54,254 overlapping notices: 100% agreement on dates, CPV,
durations, end dates and renewals, 99.9% on number of bids. Buyers are resolved by national ID, then by a unique
normalised name; every merge is logged.

## 🚀 Quickstart

```bash
uv sync
uv run python src/ted_xml.py 2024-03            # one eForms month (TED_R2=1 for 2018-2023 packages)
DUCK_MEM=6GB uv run python src/combine.py       # merge months, resolve buyers
SKIP_CASCADE=1 uv run python src/run_backtest.py
uv run python src/strict_eval.py                # same-object hits, placebo, warning time (needs ~100 GB RAM)
uv run python src/make_figures.py               # banner and figures from data/out/
```

The heavy steps run as SLURM jobs on CSC Roihu; see [csc/README.md](csc/README.md).

## 🗂️ Repository map

| Path | What it does |
|---|---|
| `src/ted_xml.py`, `src/ted_r2.py`, `src/ted_fields.py` | TED bulk XML parsers (eForms, R2.0.9) |
| `src/combine.py`, `src/build_tables.py` | merge, text table, buyer resolution |
| `src/fetch_ted.py`, `src/validate_sources.py` | TED Search API cross-check |
| `src/rules.py`, `src/cascade.py`, `src/eol_rule.py`, `src/doc_rules.py`, `src/llm_extract.py` | the rules |
| `src/harness.py`, `src/strict_eval.py` | scoring: class hit, strict hit, timing null, placebo |
| `src/rulelist.py`, `src/scorecard.py`, `src/scorecard2.py` | confidence tiers |
| `src/proof_cases.py`, `src/failure_cases.py`, `src/renewal_check.py`, `src/live_alerts.py` | cases, failures, live list |
| `src/fetch_fts.py`, `src/uk_backtest.py` | UK out-of-sample test |
| `src/make_figures.py` | banner and figures |
| `src/competitor_index.py` | competitor view: a supplier's past awards crossed with open alerts → `site/data/competitors.json` |
| `site/` | the site (Vercel): `index.html` + `home.js` + `home.css` (horizontal story, replay, model, dial, competitor view), `report.html`, `media/` (film, covers) |
| `tools/build_report.py` | builds `site/report.html` from `WRITEUP.md` |
| `tools/render_scenes.py`, `tools/web_images.py` | Blender 3-D cut-out illustrations → `site/img/r/` |
| `reel/` | the film: three.js scenes (`film.js`), ElevenLabs voice and score, `reel/tools/render_canvas.mjs`; covers in `reel/cover/` |
| `csc/` | SLURM jobs for CSC Roihu |
| `WRITEUP.md`, `docs/hub_writeup.md` | the full write-up and the hub description |

## 🔐 Data, licences and privacy

TED data © European Union, reused under the Commission's reuse policy. UK Find a Tender: Open Government Licence v3.
The Viran Hugging Face set is gated and licensed for research and hackathon use; it contains procurement officers'
contact details, so no data is committed (`data/` is gitignored) and none appears in outputs. The LLM only reads: a
quote that is not an exact substring of its document is discarded.
