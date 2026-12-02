# Checking the evidence behind Hurricane Beryl disclosures

The original check accepted a financial claim if its fields had the right shape and its quote appeared in the source. It let a Duke Energy customer count turn into a dollar amount. The follow-up requires a printed USD amount matching both endpoints, a nearby metric cue and a single identified storm. It retains the original source spans and leaves unsupported proposals for review. It does not rewrite a proposed amount or infer cash needs from a table cell. [Implementation](../verify_evidence.py) · [Frozen protocol](../evidence_protocol.json)

Both checks saw the same Qwen2.5-1.5B proposals. Helene was used to develop the check. A separate reviewer labelled the Beryl cases before the new check was run. Beryl comprises nine selected excerpts from nine SEC documents across six non-insurance issuer groups. Six excerpts contain a target impact, including four with a monetary amount. [Source selection](source-selection.md)

| Sample | Correct automatic records, original → new | Incorrect automatic records, original → new | Correct financial records, original → new |
|---|---:|---:|---:|
| Helene · development replay | 1/7 → 3/7 | 1 → 0 | 0/4 → 2/4 |
| Beryl · new source excerpts | 2/6 → 2/6 | 2 → 0 | 1/4 → 1/4 |

Five of seven Beryl extraction proposals were withheld by the new check. The two retained records were the **$109.4 million negative pretax impact** reported by Olin and **damage to a conveyor at Century Aluminum's Jamalco port facility**. Four of the six excerpts with an impact still lacked a correct automatic result. [Beryl item-level results](evidence_report.json) · [Helene replay](../helene_evidence_report.json) · [Olin 10-Q](https://www.sec.gov/Archives/edgar/data/74303/000007430324000187/oln-20240930.htm) · [Century Aluminum 10-Q](https://www.sec.gov/Archives/edgar/data/949157/000094915724000078/cenx-20240630.htm)

## What the two rejections show

1. **Competing storm estimates.** CenterPoint's July filing paired $425–475 million with the May storms and $1.2–1.3 billion with Beryl. The model chose the first range. The evidence check withheld it because the excerpt contains competing amounts. It did not recover the second range. [CenterPoint 10-Q](https://www.sec.gov/Archives/edgar/data/1130310/000113031024000093/cnp-20240630.htm)
2. **Inherited table units.** CenterPoint's annual report lists 102 in a table whose unit is millions. The line and footnote refer to projected 2025 cash requirements for Beryl restoration. The model proposed $102. The evidence check withheld it and left recovery of the column, unit and footnote to a table reader or human reviewer. [CenterPoint 10-K, liquidity and cash requirements](https://www.sec.gov/Archives/edgar/data/1130310/000113031025000040/cnp-20241231.htm)

This comparison measures exact automatic records from supplied excerpts. It is a small, selected sample with multiple filings from one issuer. It cannot establish an error rate for all disclosures. A targeted next extraction step is to preserve table units and map multiple amounts to the right event. The separate monitoring test should replay full company filings in publication order and report discovery coverage and delay.

## Reproduce the comparison

Run from this directory. The raw proposals are included.

    python ../verify_evidence.py source-pack.json model_predictions.json reference.json evidence_report_reproduced.json
