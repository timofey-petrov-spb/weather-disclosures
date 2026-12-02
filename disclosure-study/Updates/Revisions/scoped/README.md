# Can two storm loss figures be compared?

Heritage reported about $57 million of net catastrophe losses from Hurricane Milton. In a later release it reported a $57 million pre-tax impact that also included a reinstatement premium. An analyst treating those as the same measure would record a spurious repeat. The frozen comparator sent this pair to review. It also sent all three genuine revisions in the new test to review. [First Heritage release](https://www.sec.gov/Archives/edgar/data/1598665/000119312524241445/d574598dex991.htm) · [Later release](https://www.sec.gov/Archives/edgar/data/1598665/000119312525052029/d922142dex991.htm)

## What changed in the method?

An insurer may print the amount before the words identifying the loss. The second version reads that sentence order and retains the words defining the business or reported earnings measure on both dates. In Hagerty’s Ian disclosures it recovered a repeated $10 million estimate that both filings included in net income and adjusted EBITDA. The evidence supports “as reported net”. The passages give no separate reconciliation to tax or reinsurance. Markel’s $850 million repeat belongs specifically to its program services and fronting operations. A different Markel pair still needed a reader to confirm the same insurance segment in the original filings. [Ian passages and SEC originals](../holdout/source-pack.json) · [Method and freeze record](freeze.json)

## What carried over?

The method was fixed before opening the new Helene and Milton panel. The five pairs came from ten distinct filings and five insurers. HCI had appeared in development for Ian. Every filing in this panel was new to this comparison. The input supplied selected passages or cells with local context. This tests the interpretation step. Whole-document discovery was evaluated separately in the [original Ian replay](../README.md).

| Selected pairs | Comparable according to source review | Exact, first version | Exact, second version | Incorrect automatic comparisons, second version | Incomparable pairs sent to review, second version |
|---|---:|---:|---:|---:|---:|
| Two original Ian examples used during development | 2 | 2 | 2 | 0 | 0 of 0 |
| Seven earlier Ian pairs, available during the second version’s development | 3 | 1 | 2 | 0 | 4 of 4 |
| Five new Helene and Milton pairs | 3 | 0 | 0 | 0 | 2 of 2 |

An exact comparison requires the right decision, gross or net basis, both dollar amounts and the signed change. Each automatic result retains offsets into the cited text and source links. Two separate readings of the fresh sources agreed on all five decisions and endpoints. These were assisted source checks. The panel was selected to exercise accounting distinctions and cannot estimate accuracy across insurers. [Selection written before scoring](holdout/selection.md) · [Source checks](holdout/source-proof.json) · [All outputs and evidence](results.json)

### The five new cases

| Issuer and storm | What a reader can establish, USD millions | What the comparator missed or withheld |
|---|---|---|
| RenaissanceRe · Helene | Net claims and claim expenses increased from 181.065 to 217.767 (+36.702). | The loss appears as a parenthesized expense in the Helene column. The row supplies the measure and the heading supplies the thousands scale. |
| Cincinnati Financial · Helene | The total incurred loss after reinsurance increased from 178 to 233 (+55). | The event is named on the row, the business lines have separate columns, and the total for the event is in the Total column. |
| HCI · Helene | The estimate of net losses increased from 40 to 43 (+3). | The quarterly passage applies anticipated reinsurance recoveries. The annual amount is one component of an increase. The annual loss note confirms the net measure. |
| Heritage · Milton | The two 57 figures cover different costs. | Correctly withheld. The later figure includes the reinstatement premium. |
| Arch Capital · Milton | The initial Milton estimate is a range. The later disclosure pools storms. | Correctly withheld. There is no comparable pair of Milton-only point estimates. |

[Selected evidence with ten SEC links](holdout/source-pack.json) · [Source-based reference](holdout/reference.json) · [Second reading](holdout/independent-reference.json)

The immediate technical gap is reconstructing a table cell together with its row, storm, business scope, column and units. Only after those are known can a reader normalize the sign and compare reporting dates. In HCI’s prose, the words defining a component begin in a preceding clause. The second version issued no automatic numerical claims on any of these five cases.

[Recheck the original SEC table cells and prose](holdout/verify-sources.md). The optional check verifies ten original documents and tests whether each selected cell lies under the stated column and in the stated row. It caught an earlier pointer to an identical units heading in another table. [Corrected RenaissanceRe locator](holdout/provenance-correction.md)

## Reproduce the comparison

From the repository root, run the following command using Python 3.10 or later. It checks the source fingerprints, reruns both versions and validates the quoted evidence of each automatic second-version result.

```sh
python disclosure-study/Updates/Revisions/scoped/evaluate.py --check
```
