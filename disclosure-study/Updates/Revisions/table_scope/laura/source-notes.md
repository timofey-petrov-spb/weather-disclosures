# Three new Hurricane Laura comparisons

The selection protocol was recorded before searching SEC tables. All three comparisons use original 2020 quarterly and annual reports from different insurers. Each original is a new accession to the comparison. Cincinnati and RenaissanceRe had represented other storms in development. National Security Group supplies a different issuer and a catastrophe-code layout. This small, deliberately selected panel covers one storm. Its case counts describe these passages and selected cells.

| Case | Issuer | First SEC acceptance (UTC date) | Second SEC acceptance (UTC date) |
|---|---|---|---|
| FT01 | Cincinnati Financial Corporation | [2020-10-26 10-Q](https://www.sec.gov/Archives/edgar/data/20286/000002028620000082/cinf-20200930.htm) | [2021-02-25 10-K](https://www.sec.gov/Archives/edgar/data/20286/000002028621000013/cinf-20201231.htm) |
| FT02 | The National Security Group, Inc. | [2020-11-13 10-Q](https://www.sec.gov/Archives/edgar/data/865058/000086505820000051/nsec-20200930.htm) | [2021-03-19 10-K](https://www.sec.gov/Archives/edgar/data/865058/000086505821000010/nsec-20201231.htm) |
| FT03 | RenaissanceRe Holdings Ltd. | [2020-10-28 10-Q](https://www.sec.gov/Archives/edgar/data/913144/000091314420000117/rnr-20200930.htm) | [2021-02-05 10-K](https://www.sec.gov/Archives/edgar/data/913144/000091314421000029/rnr-20201231.htm) |

**Cincinnati.** The 10-Q shows the same event twice across separate period groups. The chosen value comes from the nine-month Total column. Other is a separate column covering only part of the business. The annual 10-K groups event rows by calendar year under its 2020 heading. Both tables specify millions of dollars, net of reinsurance.

**National Security Group.** In both filings the P&C table reports gross losses and loss adjustment expenses. Its catastrophe event ID is 2050. A paragraph following the table maps that ID to Laura. Thousands of dollars and claim counts occupy adjoining columns, and 2019 is an adjacent period group. The adjacent paragraph and table introduction preserve the distinction between gross table amounts and a later paragraph about net totals.

**RenaissanceRe.** The selected annual cell covers the Q3 2020 weather-related events. The footnote explicitly includes both Laura and Sally. The quarterly cell is specifically for Laura. This negative control reflects an actual change in available table granularity within the selected disclosures.

The inputs preserve printed cell text and short literal context, including SEC URLs and acceptance times from the issuers’ submissions histories. The reference is independent of model output. In each proof record, offsets are zero-based, end-exclusive indices within the element identified by its absolute XPath. The verification code collapses whitespace and interprets an HTML line break as a space. Its column check uses the displayed layout, accounts for spans and skips cells hidden with inline CSS. For instance, counting the hidden spacer cells in the Cincinnati 10-Q moves the date headings away from their values.

To verify the six originals locally, save each original filing from its official URL under the filename `<accession>.htm`. Install `lxml` and run the command below from this folder. Verification compares SHA-256, acceptance metadata, all quoted fields, row and numeric/header column alignment. The label file is never read by this source verifier.

```sh
python verify_sources.py --archive path/to/original-filings
```
