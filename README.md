# Hurricane Disclosures

A research pilot initiated by Timofey Petrov for his Mila × MSCI application. The study asks what an analyst could have known from company filings on a given date after a hurricane.

[Full study, results and limits](STUDY.md) · [One-page research note (PDF)](research-note.pdf) · [Two-storm extraction test](disclosure-study/External/README.md) · [Full-filing search](disclosure-study/Full_Filings/README.md) · [Challenge description](https://www.msci-institute.com/education/research-challenges/mila-and-msci-institute-ai-research-challenge/)

**Which filing would an analyst open?** Universal’s roughly $1bn gross loss estimate appeared in an SEC press release nearly 22 days before its 10-Q. Two search policies flagged all three early Ian filings in the study. Stopping when a primary form first named Ian skipped Universal’s release. Starting with the exhibits reached all three documents containing the selected evidence, using three of the six HTML files. [Compare the four policies and byte counts](disclosure-study/Updates/Early/README.md#when-three-alerts-hide-a-missing-estimate) · [Explore all nine filings by date](disclosure-study/Updates/README.md).

**Did the loss change?** On the original watchlist, the full-filing replay recovered HCI’s gross Ian estimate moving from $970m to $847.5m. The apparent improvement between two methods on seven familiar excerpt pairs came entirely from one insurer. On five new Helene and Milton pairs both methods sent every case to review. [HCI source calculation](disclosure-study/Updates/Revisions/README.md) · [Issuer-by-issuer sensitivity, manual queue and timing](disclosure-study/Updates/Revisions/reliability/README.md).

**Can the system read an unfamiliar insurer?** A text reader recovered IPC’s $54m Hurricane Ike revision, and a table reader recovered Odyssey Re’s $20.6m revision without selecting adjacent percentages. After freezing the method, we tested six SEC filings from three other insurers. It missed both supported comparisons and referred all three pairs to an analyst. A follow-up check showed that the first three event passages in document order displayed all four source amounts across the two comparable pairs. [Transfer results, source evidence and the twelve passages](disclosure-study/Updates/Revisions/table_scope/full_reports/stacked/mixed/README.md) · [Historical watchlist replay](disclosure-study/Updates/Revisions/table_scope/full_reports/stacked/watchlist/README.md).

**What happens after a referral?** On four filings from Flagstone and EMC, suggesting three passages per filing missed all four marked amounts. At EMC the right paragraph was already in the list, but the quoted section ended too soon. Showing every occurrence of Ike after inspecting these failures surfaced all four amounts across 34 passages. [Rank, exact source span and analyst workload](disclosure-study/Updates/Revisions/table_scope/full_reports/stacked/review/README.md).

**Worked example — what did Penn know about its Hurricane Laura claim?** One filing reported a $50.6m insurance receivable with zero cash received through quarter end. A later filing reported a $47.5m advance. By the end of 2023 the company reported $100.8m in cumulative property-damage proceeds and separately described $19.6m received for business interruption during 2023. [Read the six-filing chronology or replay it as of a date](disclosure-study/Direct_Evidence/Penn_Laura/README.md).

## What survives a change of storm or reporting period?

| What the analyst starts with | What happened |
|---|---|
| 12 excerpts from filings about Florence and Michael | The evidence-checked model returned 3 of 8 target impacts with no incorrect automatic records. One rules-based error assigned a whole segment's $63.5m sales decline to Florence. Pyxus also named tariffs. [Cases and source quotes](disclosure-study/External/README.md) |
| Every eligible periodic filing from four utility parents in a later window | The frozen search found 2 of 3 relevant filings in 7 reports, with no false alerts. The missed filing referred to an earlier accounting note for the storm connection. [Chronological replay](disclosure-study/Full_Filings/Forward/README.md) |
| A 232-page annual report and a known row label | A table on PDF page 87 linked $102m to CenterPoint Energy's estimated 2025 cash requirements for Beryl restoration. The subsidiary column repeated the amount. [Table, footnote and accounting scope](disclosure-study/CenterPoint_PDF/README.md) |

To try the review task, [download the standalone exercise](disclosure-study/External/review.html?raw=true), open it locally, and classify the nine cases without an automatic model record. Each comes with a link to the original SEC document. The [earlier two-page case](case-study.pdf) and [historical timeline explorer](explorer.html?raw=true) cover the hospital example below.

The [attribution follow-up](disclosure-study/Attribution/README.md) traces the Pyxus error to the original filing, then tests the same fix on nine new proposed amounts. It caught the known error and missed all five unsupported amounts on the new cases. Requiring a direct quote [sent all seven proposals on a further test to manual review](disclosure-study/Direct_Evidence/README.md), including three valid amounts. Restoring the surrounding paragraphs from SEC did not change those decisions.

To reproduce the published counts from a fresh checkout, use Python 3.10 or later:

```sh
python disclosure-study/reproduce.py
```

The command reruns both rules, checks the recorded language-model responses against their citations and scores archived search hits against filing-level labels. No API key, model download or network connection is needed for this replay.

## One estimate can appear in two filings

Community Health Systems reported approximately $7 million in lost revenue and additional response expenses from Hurricane Helene for Q3 2024. It disclosed that estimate twice. An analyst aggregating both records would count the same financial impact twice. [Earnings release](https://www.sec.gov/Archives/edgar/data/1108109/000095017024116674/cyh-ex99_1.htm) · [Quarterly filing](https://www.sec.gov/Archives/edgar/data/1108109/000095017024117088/cyh-20240930.htm)

| Evaluation on filings from two hospital operators | Observed result |
| --- | --- |
| Search over 11 submissions and 15,886 passages | Retrieved 36 passages including both disclosures of the $7m estimate |
| Frozen rules | Extracted neither amount with its attributed financial meaning |
| Second extractor, followed by a literal evidence check | 6 of 11 proposals passed the check. Two linked the $7m to Helene and both missed the period and status. None recovered every field. |

The second extractor attributed a $265 million asset sale to a storm. The amount appears in the filing as the purchase price. The results come from two issuers and one distinct reference estimate. [Asset sale announcement](https://www.sec.gov/Archives/edgar/data/1108109/000095017024130250/cyh-ex99_1.htm) · [Evaluation counts](results/issuer_validation.json) · [Exploratory run summary](results/model_run_summary.json)

## Run the historical replay

Requires Python 3.12. The replay, explorer and tests use no external packages. Open `explorer.html` locally for the interactive version. Switch HCA Healthcare from 31 October 2024 to 24 January 2025 to see its fourth-quarter forecast followed by an estimate once the quarter had ended.

```console
python scripts/timeline.py --issuer HCA --as-of 2024-10-31T23:59:59Z
python scripts/timeline.py --issuer HCA --as-of 2025-01-24T12:40:45Z
python -m unittest discover -s tests
```

The replay uses selected source-reviewed examples. It treats SEC acceptance time as a proxy for public availability. The study uses archived National Hurricane Center bulletins and SEC reports. For the frozen rules test, rebuild the new-issuer text corpus from the pinned archive and run the evaluation:

```console
python scripts/collect_validation.py --fetch
python scripts/check_validation.py
```

The [filing inventory](data/evaluation_filings.json) and [source audit](data/validation_reference.json) link to the underlying evidence. This portfolio edition includes the historical replay, collector and rules baseline, alongside a summary of the separate exploratory model run.
