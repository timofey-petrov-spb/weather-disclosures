# Hurricane Laura insurance proceeds at L’Auberge Lake Charles

In its 2020 Form 10-K, Penn National Gaming reported receiving **$47.5 million in insurance advances** during the fourth quarter for its Hurricane Laura claim. Previous filings disclosed damage, closure and an insurance receivable. Later reports repeated the same advance, then showed new cash receipts and separate balances for property damage and business interruption. [2020 Form 10-K, Note 4](https://www.sec.gov/Archives/edgar/data/921738/000092173821000009/penn-20201231.htm)

| SEC acceptance, UTC | What the selected filing added | Reading for the timeline |
|---|---|---|
| **2020-11-04 21:22:33** | No proceeds received through Sept. 30. A $50.6m receivable reflected probable recovery of reported repairs and write-offs. | Open claim and recognized receivable. No cash on the quarter-end record. [10-Q](https://www.sec.gov/Archives/edgar/data/921738/000092173820000041/penn-20200930.htm) |
| **2021-02-26 21:53:18** | $47.5m of advance cash received in Q4 2020. A separate $23.0m receivable remained at year end. | Record the advance as cash received. Preserve the receivable as its own measure. [10-K](https://www.sec.gov/Archives/edgar/data/921738/000092173821000009/penn-20201231.htm) |
| **2022-02-28 21:32:01** | No proceeds in 2021. Life-to-date proceeds remained $47.5m at Dec. 31, 2021. The company disclosed $35.6m received in early 2022. | Keep the FY2021 repeat and the subsequent receipt on their own dates. The exact cash day for $35.6m is unspecified. [10-K](https://www.sec.gov/Archives/edgar/data/921738/000092173822000011/penn-20211231.htm) |
| **2023-02-23 21:26:47** | $39.4m received in FY2022 and $86.9m received life to date. The claim remained open. | Use $86.9m as the latest cumulative amount at this cutoff. It already includes the 2020 advance and the 2022 receipts. [10-K](https://www.sec.gov/Archives/edgar/data/921738/000092173823000010/penn-20221231.htm) |
| **2023-11-02 20:23:27** | $100.8m cumulative property-damage receipts through Sept. 30, plus $14.0m business-interruption receipts by Sept. 30. The final business-interruption payment of $5.6m followed the period end. | Keep coverage and receipt windows separate. The later payment was visible in this filing but belongs after Sept. 30. [10-Q](https://www.sec.gov/Archives/edgar/data/921738/000092173823000050/penn-20230930.htm) |
| **2024-02-22 14:01:33** | $100.8m life-to-date property-damage receipts and $19.6m business-interruption receipts through Dec. 31, 2023. | The annual total for business interruption includes the final $5.6m payment. The source identifies the business-interruption payment as final and supplies no overall settlement figure. [10-K](https://www.sec.gov/Archives/edgar/data/921738/000092173824000012/penn-20231231.htm) |

Keep the record keyed to the filer’s CIK `0000921738`, the L’Auberge property and Hurricane Laura. PENN Entertainment is the later name of the same filer. Penn’s October 2020 earnings release discusses Laura and Delta together in its relief section and describes community support, a separate measure. Caesars’ insurance settlement for the Isle of Capri is a different filer and Lake Charles property. [Penn October 2020 release](https://www.sec.gov/Archives/edgar/data/921738/000092173820000037/exhibit991-q32020.htm) · [Caesars 2022 Form 10-K](https://www.sec.gov/Archives/edgar/data/1590895/000159089523000070/czr-20221231.htm)

The 2020 annual cash-flow statement also shows $32.7m within investing activities. Use Note 4 for the full advance rather than treating that presentation line as a second payment. The accounting note distinguishes receipts, probable recoveries and costs. The timeline orders selected records by EDGAR acceptance and does not estimate dissemination latency or exhaustively test earlier reporting. [Structured records and SEC index links](records.json) · [SEC submissions history](https://data.sec.gov/submissions/CIK0000921738.json)

### Replay what the filings showed at a given moment

Run these commands from the repository root. The first ends one second before acceptance of the annual report. The second includes that report and the $47.5m advance, while preserving the separately recorded receivable. Use `--json` to include supporting passages. The replay shows each disclosure separately and never adds receipts to a receivable or repeated cumulative balances.

```sh
python disclosure-study/Direct_Evidence/Penn_Laura/as_of.py --as-of 2021-02-26T21:53:17Z
python disclosure-study/Direct_Evidence/Penn_Laura/as_of.py --as-of 2021-02-26T21:53:18Z
```
