# R9: EIB financing as an early signal (tested, did not work)

**Idea.** A public buyer that borrows from the European Investment Bank has a capital project. The EIB publishes a
summary sheet (release date, promoter, cost, scope) on eib.org, and 41% of sheets state that tenders will be
published in the EU Official Journal. So: sheet released on date X → expect the promoter's tenders after X.

**Data.** 17,124 EIB projects listed; 4,124 sheets fetched (EU/EEA, status from 2016); 3,849 parsed
(`src/funding/eib_fetch.py`). Release dates were checked against Internet Archive snapshots (`src/funding/wayback.py`).

**Test** (`src/funding/r9_api.py`, TED Search API). For each sheet with distinctive project words (proper nouns
left after a dictionary and multilingual stop list), we searched TED full text in the promoter's country, 24 months
before and after the release date. If the words hit more than 30 notices, the rule abstains (place names, common
words). Control: the same search in the 24 months before the release. Calibration: releases up to 2022; test:
2023-24.

| | Calibration | Test | All |
|---|---:|---:|---:|
| Sheets queried | 234 | 160 | 394 |
| Abstained (words not distinctive) | 171 | 106 | 277 |
| Scored | 63 | 54 | 117 |
| Named contract notice in the 24 m **after** | 38.1% | 40.7% | 39.3% |
| Named contract notice in the 24 m **before** (control) | 42.9% | 33.3% | 38.5% |
| Projects with any named notice | 32 | 25 | 57 |
| ...where the EIB sheet came after the first named notice | 84% | 72% | **79%** |

**Result: no signal.** Named tenders are about as likely before the sheet as after it. In 79% of projects with a
named tender, the EIB sheet came after the first one. EIB financing is decided late, once the promoter's plans and
first procurements are under way. Example: Cliniques universitaires Saint-Luc tendered "HospitaCité" works from
May 2022; the EIB sheet was released in November 2026.

Of the 12 "sheet first, tender later" cases, a manual read found one true match:
[Nice Côte d'Azur, Haliotis 2 wastewater plant](https://www.eib.org/en/projects/all/20220408), sheet released
2024-03-27, then [264246-2024](https://ted.europa.eu/en/notice/-/detail/264246-2024), 2024-05-03, marine monitoring
"pendant les travaux de la nouvelle station d'épuration Haliotis 2", with no PIN before it. The other 11 were full-text
hits on unrelated notices.

**Known biases.** Cancelled or withdrawn projects do not appear on eib.org (no such status among 17,124), so the
sample covers only projects that went ahead. Exact buyer-level matching (`src/funding/r9_eib.py`, against the local
TED copy) is written but not run yet.

**What it could still be useful for:** a confirmation stage, not a leading signal. "The project is funded and its
scope is X" can update an existing alert (expiry, PIN) for later phases such as fit-out and equipment. It does not see
the first tenders coming.
