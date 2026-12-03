# Finding a storm loss in the complete filing

The [incurred-loss and reinsurance-note study](stacked/mixed/scoped_events/loss_measure/README.md) examines the two ways the same dollar figure acquired different financial meanings and tests the repairs on other insurers.

The [event-year and recovery-basis study](stacked/mixed/scoped_events/README.md) follows the Blue Capital Re and James River misses, with a separate, blinded test on more registrants. The [preceding narrative and grouped-column study](stacked/mixed/README.md) documents the two Ike comparisons.

National Security Group put **2050** in its catastrophe table and named Hurricane Laura in the paragraph underneath it. Its 10-Q placed **11,476** in the loss column and **758** in the adjacent claims-count column. The loss is $11.476 million because the table is in thousands of dollars. Its 10-K later reported **$18 million** in the same segment and on the same gross basis. [Quarterly filing](https://www.sec.gov/Archives/edgar/data/865058/000086505820000051/nsec-20200930.htm) · [Annual filing](https://www.sec.gov/Archives/edgar/data/865058/000086505821000010/nsec-20201231.htm)

The method starts from two complete SEC HTML filings, their metadata and a storm name. It searches the tables, follows an explicit definition of a catastrophe code in nearby text, and locates the monetary cell under its dated column. It records the row label, unit, business scope, reporting period and source locations. It sends a pair to review when it cannot identify a common loss measure in comparable periods. The caller supplies the filings. This experiment measures the work from those documents to a cited comparison. [Evaluation protocol](protocol.md) · [Frozen source and tests](freeze.json)

### Returning to the three Laura cases

| Issuer | Through September 30, 2020 | Through December 31, 2020 | What the filings support |
|---|---:|---:|---|
| Cincinnati Financial | $46m | $45m | Net catastrophe loss and expenses, South (Laura) row, Total column across property and casualty lines. |
| National Security Group | $11.476m | $18m | Gross reported P&C losses and loss adjustment expenses, event code 2050. |
| RenaissanceRe | | | The annual report grouped Laura with other third-quarter weather events. A Laura-only comparison went to review. |

On the two supported comparisons the earlier selected-cell method scored **0/2**. The full-filing method scored **2/2** on these now-familiar development cases. Both before values come from the nine-month period, even where an identical amount was printed under the third quarter. All four selected cells matched the previously recorded SEC locations. These are changes in reported losses between accounting periods. [Cincinnati 10-Q](https://www.sec.gov/Archives/edgar/data/20286/000002028620000082/cinf-20200930.htm) · [10-K](https://www.sec.gov/Archives/edgar/data/20286/000002028621000013/cinf-20201231.htm) · [Predictions and cell locations](development/results.json) · [Earlier panel](../laura/README.md)

In copies held in memory, replacing 2050 with a different code in both the table and definition preserved the result. Breaking only the annual definition sent the pair to review. Changing the claims count had no effect. Changing the monetary cell changed the output by the correct dollar multiple. Separate edits to Cincinnati’s quarter, nine-month total and business-line column confirmed which cells the method followed. These six checks use deliberately altered documents. [Checks and outcomes](development/perturbations.json)

### Transfer to three other insurers

The frozen method processed six complete reports from United Fire & Casualty, Validus and Platinum. All three are new SEC registrants for this comparison series. The selector documented historical corporate-family overlaps and earlier candidate lists separately. Each report was retrieved intact and checked against its fingerprint. The source selector had no access to the predictor or its outputs while choosing and labeling the cases. [Selection and original filings](new_insurers/source-notes.md) · [Source freeze](new_insurers/source-freeze.json)

| Storm and insurer | What the original reports support | Frozen method |
|---|---|---|
| Katrina · United Fire & Casualty | Net losses and loss settlement expenses from $15.750m to $178.193m. The filing lists reinsurance reinstatement premiums separately. | Review. The annual column label is split across three header rows. The reporting period is described outside the data row. |
| Ike · Validus | Consolidated net losses and loss expenses from $183.372m to $260.567m. | Review. The interim table puts the event above the individual lines of business. The annual table puts the event on a row under a multi-level Total column. Reading a subsidiary column or the net effect after premiums would answer a different question. |
| Katrina · Platinum | The quarterly loss figure combines Katrina and Rita. The annual figure also includes Wilma. | Review. The source reviewers found no comparable pair of Katrina-only company losses across these two filings. |

The method produced **zero exact comparisons out of two supported changes** and **zero incorrect numerical comparisons**. It passed all three pairs to a reader. The locator produced no eligible monetary record in any of the six filings. The failure on these reports occurred before comparing the two dates. A queue-everything policy has the same workload on this small panel. The next table-reading problem is assembling a loss measure from stacked heading rows and carrying an event section down to its consolidated total. [Every prediction and reference decision](new_insurers/results.json) · [Loss cells, duplicate occurrences and context](new_insurers/source-proof.json)

A second source reader independently checked the six original reports without seeing the first labels or predictions. The two research-assisted readings agreed on the three decisions, bases and endpoints. At Validus the reported effect on income after reinstatement premiums also changed, from $165.015m to $235.113m. That series answers a different question from the $183.372m to $260.567m loss-and-expense comparison. [Second reading](new_insurers/second-review.json) · [Validus 10-K](https://www.sec.gov/Archives/edgar/data/1348259/000095012309003667/y74792e10vk.htm)

### Reproduction

From this directory, the following commands replay the archived decisions without downloading documents. Rerunning the locator itself requires Python 3.10 or later, `lxml` and the original SEC HTML bytes. Store each document in the archive directory as `ACCESSION.htm`. Use `--contact "Organization contact@example.com"` with `--raw-dir` to download missing originals from the manifest with your own identifying SEC User-Agent. Downloads are checked against the frozen hashes.

```sh
python evaluate.py development --check
python evaluate.py new_insurers --check
python evaluate.py development --raw-dir path/to/laura-html --check
python evaluate.py new_insurers --raw-dir path/to/holdout-html --check
python verify_evidence.py development --raw-dir path/to/laura-html
python perturb.py --raw-dir path/to/laura-html --check
python new_insurers/verify_reference_sources.py --archive path/to/holdout-html
```
