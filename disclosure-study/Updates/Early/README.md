# Hurricane Ian disclosures before the September 10-Q

Both insurers furnished their own Ian-related financial information before their September-quarter 10-Q. Universal's qualifying update led its 10-Q by **21 days, 23 hours, 18 minutes, 12 seconds**. HCI's qualifying earnings exhibit led its 10-Q by **23 hours, 31 minutes, 36 seconds**. In each case the evidence was in an attached release. [Item-level record](source-review.json)

| Issuer | Earliest qualifying SEC acceptance in the window | Effect stated in the release | September 10-Q acceptance |
|---|---|---|---|
| Universal Insurance Holdings | 2022-10-11 21:13:37 UTC · [0000891166-22-000107](https://www.sec.gov/Archives/edgar/data/891166/000089116622000107/0000891166-22-000107-index.htm) | Estimated approximately $1 billion of gross ultimate loss, before reinsurance. [EX-99.1](https://www.sec.gov/Archives/edgar/data/891166/000089116622000107/hurricaneianupdate.htm) | 2022-11-02 20:31:49 UTC · [0000891166-22-000114](https://www.sec.gov/Archives/edgar/data/891166/000089116622000114/0000891166-22-000114-index.htm) |
| HCI Group | 2022-11-08 21:30:16 UTC · [0000950170-22-023268](https://www.sec.gov/Archives/edgar/data/1400810/000095017022023268/0000950170-22-023268-index.htm) | A $12.6 million adjustment reduced benefits under a retrospective reinsurance contract due to Ian. [EX-99.1](https://www.sec.gov/Archives/edgar/data/1400810/000095017022023268/hci-ex99_1.htm) | 2022-11-09 21:01:52 UTC · [0000950170-22-023815](https://www.sec.gov/Archives/edgar/data/1400810/000095017022023815/0000950170-22-023815-index.htm) |

Universal described its estimate as “Universal estimates its overall gross ultimate loss to be approximately $1 billion”. HCI described an adjustment to “reduce benefits under a multi-year reinsurance contract with retrospective provisions as a result of Hurricane Ian.” These are different financial measures. The Universal release also described a $3 billion reinsurance tower, which measures coverage capacity. [Universal release](https://www.sec.gov/Archives/edgar/data/891166/000089116622000107/hurricaneianupdate.htm) · [HCI release](https://www.sec.gov/Archives/edgar/data/1400810/000095017022023268/hci-ex99_1.htm)

## Complete current-report inventory for the window

| Acceptance UTC | Filing index | Primary document | Earnings or press exhibit |
|---|---|---|---|
| 2022-10-11 21:13:37 | [UVE 0000891166-22-000107](https://www.sec.gov/Archives/edgar/data/891166/000089116622000107/0000891166-22-000107-index.htm) | Announces an Ian update and points to the release. [8-K](https://www.sec.gov/Archives/edgar/data/891166/000089116622000107/uve-20221011.htm) | First qualifying UVE disclosure in scope. [EX-99.1](https://www.sec.gov/Archives/edgar/data/891166/000089116622000107/hurricaneianupdate.htm) |
| 2022-10-27 20:23:45 | [UVE 0000891166-22-000109](https://www.sec.gov/Archives/edgar/data/891166/000089116622000109/0000891166-22-000109-index.htm) | Announces September earnings and points to the release. [8-K](https://www.sec.gov/Archives/edgar/data/891166/000089116622000109/uve-20221027.htm) | Quarterly earnings reports $111.0 million of retained Ian losses and repeats the gross estimate, each on its own basis. [EX-99.1](https://www.sec.gov/Archives/edgar/data/891166/000089116622000109/a3q22uveex-991xearningspre.htm) |
| 2022-11-08 21:30:16 | [HCI 0000950170-22-023268](https://www.sec.gov/Archives/edgar/data/1400810/000095017022023268/0000950170-22-023268-index.htm) | Gives earnings and conference-call arrangements. [8-K](https://www.sec.gov/Archives/edgar/data/1400810/000095017022023268/hci-20221108.htm) | First qualifying HCI disclosure in scope. [EX-99.1](https://www.sec.gov/Archives/edgar/data/1400810/000095017022023268/hci-ex99_1.htm) |

The audit starts at the NHC's 2022-09-28 19:10 UTC public update and stops before each issuer's first eligible 10-Q. The complete issuer submission snapshots yielded three 8-Ks and zero 8-K amendments in those intervals. All three filing indexes, three primary documents and three attached EX-99.1 releases were checked. Each accession counts once. A filing qualifies when the issuer describes an effect of Ian on its businesses, claims or finances. An announcement that a release exists does not qualify on its own. [NHC update](https://www.nhc.noaa.gov/archive/2022/al09/al092022.update.09281909.shtml) · [HCI submissions](https://data.sec.gov/submissions/CIK0001400810.json) · [Universal submissions](https://data.sec.gov/submissions/CIK0000891166.json)

An attached release uses the acceptance time of its 8-K for this replay. The lead is the difference between SEC acceptance timestamps. Other publication channels and delivery delay fall outside the measurement. HCI's November exhibit expressly refers to views disclosed in October, before the earliest qualifying HCI accession in this inventory. [HCI earnings release](https://www.sec.gov/Archives/edgar/data/1400810/000095017022023268/hci-ex99_1.htm)

## When three alerts hide a missing estimate

We replayed four ways to read the same three filings. Each 8-K had a primary form and one press release. An alert required the storm name. A separate source check identified the document and text block containing one financial observation for each filing. Routing used document roles and the name search. The source judgments were used only to score what the reader could reach. [Decisions for each 8-K](coverage.json)

| Order of reading | HTML documents read | Original HTML bytes | Filings flagged | Filings where the selected evidence document was read |
|---|---:|---:|---:|---:|
| Primary form only | 3 | 149,242 | 1 | 0 |
| Primary first, stop if it names Ian | 5 | 1,898,341 | 3 | 2 |
| Press releases first, read the primary if none names Ian | 3 | 1,759,145 | 3 | 3 |
| Read the primary and every press release | 6 | 1,908,387 | 3 | 3 |

Stopping at the first event mention skipped the October 11 release with Universal’s roughly $1bn estimate. Reading the releases first retained all three selected evidence documents while reading **7.8% fewer HTML bytes** than reading everything. The largest release accounts for most of the bytes. A reduction from six documents to three therefore says little about elapsed time. The byte counts exclude index pages, compression, caches and connection overhead.

Even when all six documents were read, only two of the three selected observations lay inside a block matched by the name search. Universal’s October 11 estimate appeared one paragraph after a match. This retrospective test covers three relevant filings from two insurers during Ian. It measures access to evidence. Identifying which number in a paragraph is an attributable loss still requires a separate check. [October 11 primary form](https://www.sec.gov/Archives/edgar/data/891166/000089116622000107/uve-20221011.htm) · [Press release and estimate](https://www.sec.gov/Archives/edgar/data/891166/000089116622000107/hurricaneianupdate.htm)

Run `python coverage.py --check` from this directory to reproduce the table. Add `--raw-dir PATH_TO_ARCHIVE` to recheck the six document fingerprints, search every original HTML block and locate the selected quotations.

## Reproduce the inventory

[Inventory](inventory.json) preserves the scoped accession list and original submission hashes. [Source review](source-review.json) records the retrieved index and document hashes, the item-level decisions, and the supporting quotes. To reselect accession membership, run `inventory.py` with the original SEC submission JSON files in a directory, or supply an identifying SEC User-Agent with contact information to retrieve a fresh copy. The fresh source bytes can change when newer filings enter the submission history.

```text
python inventory.py --metadata-dir PATH_TO_SEC_JSON --check
python inventory.py --contact "Organization research-contact@example.org" --check
```
