# Comparing storm losses across complete reports

The new table reader recovered two previously missed revisions on the cases used to build it. On three further registrants, all six original filings produced zero candidate observations. The new reader and its predecessor referred all three pairs to an analyst. Neither improved on always referring cases in this test. [Scientific report](../../../../../../STUDY.md) · [Evaluation design](protocol.md) · [Method freeze](freeze.json)

| Panel | Filings / pairs | Comparable pairs | Earlier reader exact | New reader exact | New reader wrong | Pairs in new reader's review queue |
|---|---:|---:|---:|---:|---:|---:|
| Original Laura cases | 6 / 3 | 2 | 2 | 2 | 0 | 1 |
| Reopened cases used for development | 6 / 3 | 2 | 0 | 2 | 0 | 1 |
| First scored pairs at three additional registrants | 6 / 3 | 2 | 0 | 0 | 0 | 3 |

The all-review policy releases zero numbers and places all three pairs in its queue on each panel. In the first two panels the new reader recovered all eight reference cells for its four released pairs. The separate historical [Ike watchlist](watchlist/README.md) overlaps these data. It is an experiment with a clock and a filings index, not another independent replication.

## Why the known cases changed

- United Fire's Katrina column heading is split vertically. Joining the parts over the same numerical cells recovers net catastrophe losses and settlement expenses of $15.750m for the three months to September 2005 and $178.193m for the full year.
- Validus's quarterly table introduces Ike above multiple lines of business. Taking the consolidated 'All lines' subtotal, and matching it to the annual total of net incurred losses and loss expenses, gives $183.372m and $260.567m. The parallel earnings figures include reinstatement premiums. The nine-month caption independently corroborates the scale with a rounded figure; the code checks whether exactly one scale is consistent.
- Platinum pools Katrina and Rita in the interim and adds Wilma in the year-end basket. The method withheld a Katrina-only comparison. [Originals and reviewed alternative cells](../new_insurers/source-notes.md)

A controlled replay changed headers, units, period, duplicate subtotals and neighboring premium/EPS figures. The reader passed 26 of 26 preset checks on four familiar originals. These include two unmodified scenarios and two reserializations. In one counterfactual, changing just one annual consolidated total made the two source displays disagree. The desired behavior was to stop and refer the pair. Counterfactuals evaluate specific invariants, not out-of-sample accuracy. [Cases and actual outputs](controls.json)

## Where transfer failed

| Registrant and storm | What the original documents support | Why the pair went to review |
|---|---|---|
| IPC Holdings · Ike | $106m to $160m, net losses in narrative. Change +$54m. | A table-only loss locator returned no observation. Gustav has a separate amount in the same discussion. |
| Odyssey Re · Ike | $123.2m to $143.8m, consolidated losses and loss adjustment expenses. Change +$20.6m. | Both narrative and tables give the amounts. The relevant Total group contains dollar and percentage subcolumns. The loss definition and units are outside the group heading; the reader produced no eligible cell. |
| Transatlantic · Ivan | The interim $165m and annual $215m are pre-tax baskets of multiple natural disasters. The annual basket also includes a tsunami. | Review was appropriate. Subtracting these totals cannot isolate Ivan. |

The later source panel used different CIKs from all prior scored revision panels. The two positives both involve Ike. IPC's files had appeared in a candidate cache and Validus acquired IPC after the dates studied. The roster intentionally retained one pooled control and two positives. [Selection and skips](unseen/selection.md) · [Source readings and organizational overlap](unseen/source-notes.md) · [Six reports with URLs and hashes](unseen/source-pack.json) · [Pair-level predictions](unseen-results.json)

## Reproduction

From this directory, the first two commands use the archived predictions. The remaining commands operate on the original filings. Supply an identifying contact to restore missing SEC originals into a local directory. The old and new states of the predictor remain separately fingerprinted.

```text
python evaluate_panels.py unseen --check
python watchlist/as_of.py --as-of 2009-02-27T19:10:09Z --check
python evaluate_panels.py unseen --raw-dir raw --contact "Your name your-email@example.org" --check
python unseen/verify_reference_sources.py --archive raw
python evaluate_panels.py reopened --raw-dir raw --contact "Your name your-email@example.org" --check
python verify_cells.py reopened --raw-dir raw
python perturb_headers.py --raw-dir raw --check
```

Replace `unseen` with `laura` or `reopened` for the other panel. Per-pair archives preserve evidence and both policy predictions for [Laura](laura-results.json) and the [reopened issuers](reopened-results.json). The additional [review-queue experiment](review/README.md) asks whether a reader can reach the source passage after an automated abstention.
