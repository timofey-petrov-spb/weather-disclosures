# Reading a storm loss from a selected table cell

RenaissanceRe printed its Hurricane Helene claims expense in parentheses under the storm’s column, in thousands of dollars. Cincinnati Financial printed the storm on a row, with business lines and their total across columns. A previous sentence-based method missed both comparisons. This experiment revisits the same filings after that failure was known. [Earlier five-pair test](../scoped/README.md)

| Five previously studied pairs | Exact changes among three comparable pairs | Wrong automatic comparisons | Pairs still needing review |
|---|---:|---:|---:|
| Previous version, original passages and cells | 0 | 0 | 5 |
| Table rule, identical inputs | 1 | 0 | 4 |
| Same table rule with four additional source fields selected by an analyst | 2 | 0 | 3 |

The third row includes manual work in the two Cincinnati filings. It saved one further numerical comparison after the analyst supplied the omitted context. Both genuinely incomparable controls remained in review in every row. The three prose pairs fell back to the previous version, which missed HCI’s Helene change. All nine previously studied Ian pairs gave identical outputs to the previous version. [Per-pair predictions and evidence](results.json)

**RenaissanceRe.** The cell changed from (181,065) in the quarterly filing to (217,767) in the annual filing. Both row labels specify net claims and claim expenses incurred. The storm column, thousands heading, dollar marker and consolidated reporting context are supplied in the original inputs. On a positive loss-magnitude basis the disclosed expense increased by **$36.702 million**, from $181.065 million to $217.767 million. The output retains the original signs and both periods. These are incurred amounts in the respective reporting windows. Establishing a change in an estimate of *ultimate* loss would require further evidence on how the issuer defined that estimate. [10-Q](https://www.sec.gov/Archives/edgar/data/913144/000091314424000125/rnr-20240930.htm) · [10-K](https://www.sec.gov/Archives/edgar/data/913144/000091314425000009/rnr-20241231.htm)

**Cincinnati Financial.** The original excerpts include the Helene row, Total column and unit heading. The quarterly period heading ends at “September 30,” and the annual excerpt omits the enclosing section identifying the consolidated property casualty business. The comparator withholds a result. In an additional run, an analyst supplied the 2024 year group on both rows, the annual table description identifying calendar years and the annual business section heading. The rule then recovered **$178 million to $233 million** in incurred losses net of reinsurance. The verifier checks the original HTML fingerprints, exact text, nearest year group and the earlier filing audit of each selected row and column. The business section was selected by a reader. [10-Q](https://www.sec.gov/Archives/edgar/data/20286/000002028624000063/cinf-20240930.htm) · [10-K](https://www.sec.gov/Archives/edgar/data/20286/000002028625000009/cinf-20241231.htm) · [Four supplemental fields and source positions](context-supplement.json)

## What goes into a prediction?

The rule consumes one candidate cell per filing together with its transcribed labels. It requires the same SEC issuer, chronological acceptance dates, a single named storm, a supported accounting measure, dollar scale and compatible reporting periods. For the two supported layouts it either follows the named event column to the expense row or requires a row dedicated to the storm and a Total column for the consolidated business. Negative expense contributions and negative catastrophe developments have different meanings. The latter go to review. The dollar symbol is interpreted under this study’s USD reporting convention. Foreign and ambiguous units go to review.

The cell positions come from the earlier source-selection work. This experiment measures the comparison of already located evidence. It does not measure document retrieval, analyst time, the accuracy of automatic cell location or performance on a new sample. The separate [original table verifier](../scoped/holdout/verify-sources.md) checks those archived positions against the underlying SEC HTML. Dates, fiscal scope, period nesting and unit changes have synthetic regression checks. Issuer-specific values and filing locations are confined to source data, examples and verification. [Frozen comparison code](table_method.py) · [Method fingerprint](freeze.json)

### A second freeze after counterexamples

The first table rule still compared two totals for the same storm when their regional coverage changed from Midwest to South. It also read a quarterly or explicitly fiscal-year description containing the words “calendar years” as a full calendar year. A second version requires the same normalized event-row label and accepts only a complete affirmative calendar-year description in this field. It withheld all four synthetic counterexamples, including one restricted to loss development. The second version made the same decisions on all nine prior Ian inputs, the five original Helene/Milton inputs and the same five pairs with the analyst’s supplemental fields. These counterexamples guided the fix. [Regression cases](test_guarded.py) · [Second frozen version](guard-freeze.json)

## Transfer to a different storm

After both freezes, the source selector supplied six new filings about Hurricane Laura. The guarded version sent all three pairs to review, including the two comparable changes in reported loss. The sole new issuer, National Security Group, used a catastrophe code and a gross-loss column. [Results with links to the original filings](laura/README.md)

## Reproduce

Run the archived comparison from the repository root with Python 3.10 or later.

```sh
python disclosure-study/Updates/Revisions/table_scope/replay.py --check
python -m unittest discover -s disclosure-study/Updates/Revisions/table_scope -q
```

For the optional source check, install `lxml` and place the two original Cincinnati HTML files in a directory under their SEC filenames, accessions with the `.htm` extension, or the `CINFQ.htm` and `CINFK.htm` archive aliases. This verifies the four supplemental fields against those original bytes.

```sh
python disclosure-study/Updates/Revisions/table_scope/verify_context.py --archive path/to/original-filings
```
