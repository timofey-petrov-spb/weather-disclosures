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

## Reproduce the inventory

[Inventory](inventory.json) preserves the scoped accession list and original submission hashes. [Source review](source-review.json) records the retrieved index and document hashes, the item-level decisions, and the supporting quotes. To reselect accession membership, run `inventory.py` with the original SEC submission JSON files in a directory, or supply an identifying SEC User-Agent with contact information to retrieve a fresh copy. The fresh source bytes can change when newer filings enter the submission history.

```text
python inventory.py --metadata-dir PATH_TO_SEC_JSON --check
python inventory.py --contact "Organization research-contact@example.org" --check
```
