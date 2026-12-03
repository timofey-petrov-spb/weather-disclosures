# Matching the storm, accident year and loss basis

The previous reader missed an Irma revision at Blue Capital Re and a repeated Ian figure at James River. Both became development cases. The new reader works from unmodified complete SEC filings. It can connect an event cell with its own date and period columns, carry a named recovery agreement into the comparison, and distinguish two current and prior-year claims in the same sentence. [Evaluation design](protocol.md) · [Frozen source and dependencies](freeze.json)

| Company | Can the two observations be compared? | Check that prevents the misleading answer |
|---|---|---|
| Blue Capital Re · Irma in 2017 | Yes. Losses and loss adjustment expenses rose from **$35.7m** for nine months to **$36.6m** for the year, a **+$0.9m** revision. | The table note nets out the specified BW retrocessional recovery. The separate ILW swap is excluded from that named adjustment. In the annual row, Matthew and its 2016 amount belong to the neighboring block of columns. |
| James River · Ian in 2022 | Yes. Current-accident-year net catastrophe losses of **$5.0m** appear for both nine months and the full year, so the change is **$0**. | The comparison uses the current Ian clause on each date. The same disclosure gives **$5.0m** for Ida in 2021. Identical numbers alone do not identify the event. |
| Third Point Re · Irma | Review. The company discusses a group of catastrophes without a separate amount for Irma. | An industry-wide estimate and a company-wide catastrophe total cannot establish a single-storm company loss. |

The Blue Capital interim row repeats $35.7m in two columns. The program and independent reference selected the nine-month cell. Changing Matthew's amount in a copy of the annual filing left the Irma result intact. Changing Irma's annual amount to $31.6m changed the signed result to **−$4.1m**. For James River, changing the comparative Ida amount from $5m to $9m preserved the $5m Ian amount. Changing the current Ian amount to $7.5m produced **+$2.5m**. Replacing the current storm name caused a referral. [Original records and scope](../transfer/source-notes.md) · [Blue Capital perturbations](blue-controls.json) · [James River checks on the full HTML](test_period_prose.py)

The prior method recovered neither development target. The new version recovered both and withheld the pooled control. On nine earlier regression pairs it preserved six exact comparisons and withheld the three noncomparable pairs. These cases measure the repair and detect regressions; all had been examined before the new-issuer test. [Development candidates and source positions](blue_james-run.json)

## What carried over to six other insurers?

The automatic reader and its evaluation protocol were [committed before the test](https://github.com/timofey-petrov-spb/weather-disclosures/commit/b14c3d482055e92ccefa49e24b10676991dfdc78). A separate source reader applied a fixed selection rule to 47 issuer-year positions and enrolled six distinct registrants. For four, the two reports identify a comparable loss. For two, the company pools several events. Twelve SEC originals, 56 checkable source excerpts and the screening ledger are [available with the reference readings](new_issuers/source-notes.md).

| Workflow on the same six pairs | Correct dollar pairs out of 4 | Correct dollar pairs **and** loss definition out of 4 | Pooled cases correctly withheld out of 2 | Referrals out of 6 |
|---|---:|---:|---:|---:|
| Frozen rules on original reports | 0 | 0 | 2 | 6 |
| Local Qwen2.5-1.5B on capped evidence packets, with quoted evidence required | 0 | 0 | 2 | 6 |
| Separate model reading the same packets without reference answers | 3 | 2 | 2 | 3 |

The automatic reader produced no qualifying candidate on either date in any of the six cases. Across all four comparable pairs, the selected packets displayed the right dollar string in the independently marked original row or paragraph on **both dates, 8 of 8 reports**. Looking at just the first three passages presented per filing reached six of those eight locations. A whole row can repeat a number in separate columns. Reaching that row measures access to evidence. Identifying which figure answers the question is a further step. [Passage-by-passage check](packet_test/access.json) The separate model made three claims using the 57 passages supplied across 12 documents. All three claims passed the frozen check of literal quotes, dollars, gross/net basis and revision status. Comparing what its explanations *said the figures measured* against the independently sealed reference removed one apparent success. [Automatic decisions](new_issuers-run.json) · [Packets and sealed responses](packet_test/decision-seal.json) · [Literal score](packet_test/results.json) · [Financial-definition audit](packet_test/measure-audit.json)

| Company and storm | What the original reports support, in USD millions | What the separate packet reading got right or missed |
|---|---|---|
| Selective · Ida | 43 → 41.5, net after the same property catastrophe treaty | Found the $1.5m decrease. The annual table gives the more precise $41.5m. |
| Mercury · Ida | Ida reported with other events | Correctly withheld a single-storm amount. |
| Greenlight · Ida | Catastrophe figure includes several events | Correctly withheld a single-storm amount. |
| Travelers · Ida | Losses **incurred** in the nine months and full year, 425 → 417 | Cited **estimated ultimate** losses, also 425 → 417. The $8m drop is real for both series. The explanation identifies only the ultimate-loss series. |
| Everest Re · Ida | Consolidated net catastrophe losses, 463 → 460 | Referred the pair. The excerpts show the amounts, but establishing the net basis requires reconciling the consolidated totals with a separate note. |
| Progressive · Ian | Property segment's retained losses including allocated adjustment expenses, 200 → 200 | Identified the same segment, inclusion of expenses and occurrence cover on both dates. |

All six registrants were new to paired-revision scoring. Progressive's two filings had already appeared in an earlier single-report extraction test. Excluding that pair leaves **one definition-correct comparison in three** on previously unscored document pairs, and both pooled referrals. Three of the six registrants were entirely new to project scoring, with just one comparable pair among those three. Five pairs concern Ida. These are counts on a selected historical sample. [Overlap with earlier data](new_issuers/prior-overlap.json) · [Selection and stopping rule](new_issuers/selection.md)

For Travelers, the September row contains 425 in three separate cells: quarterly incurred losses, nine-month incurred losses and estimated ultimate losses. The annual row repeats 417 across two different measures. Preserving the term *net* and attaching the whole row to an answer does not resolve that ambiguity. The instructions allowed a separately identified estimate and preferred incurred losses where available. The ultimate-loss series is supported by the SEC filings. It earned no credit for the primary incurred-loss target. The subsequent [cell-by-cell review](packet_test/travelers-columns.json) shows each figure with its own heading and period. This is a retrospective aid for inspecting a row an analyst has located. Changing just the ultimate-loss cell in a copy of each original left every incurred-loss cell intact. The helper also accepts a different selected row and an explicit header boundary. [Column reader](column_evidence.py) · [Column and mutation tests](test_column_evidence.py)

## Reproduction

The archived study runs offline with the Python standard library. Reading original SEC documents additionally requires lxml. Run the following in this directory; provide your identifying User-Agent when downloading missing originals.

```text
python run.py new_issuers --check
python run.py new_issuers --raw-dir raw --contact "Your name your-email@example.org" --check
python run.py blue_james --raw-dir raw --contact "Your name your-email@example.org" --check
python verify_sources.py blue_james --raw-dir raw
python blue_controls.py --raw-dir raw
python test_period_prose.py --raw-dir raw
python blind.py new_issuers/source-pack.json --raw-dir raw --output-dir replay
python audit_readers.py --check
python audit_readers.py --access --check
python audit_measure.py --check
python audit_measure.py --raw-dir raw --check
python test_column_evidence.py --archive raw
python new_issuers/verify_reference_sources.py --archive raw
```

The packet-only reading has a separate [fixed instruction](reading-instructions.txt). Packets contain at most eight event passages per filing and retain nearby table headings and text. The local comparison uses the project's pinned Qwen2.5-1.5B Q4_K_M weights (Qwen repository revision `91cad51170dc346986eccefdc2dd33a9da36ead9`) and llama.cpp build b12969, Vulkan offload with a 16,384-token context. To rerun local inference, start a compatible localhost server with model alias `filings-qwen` on port 18797 and run `python local_reader.py replay/packets.json`. Outcomes can depend on model, build and hardware. Replaying the archived responses requires no server. [Pinned model release](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF/tree/91cad51170dc346986eccefdc2dd33a9da36ead9)
