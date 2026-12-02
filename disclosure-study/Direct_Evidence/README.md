# When should a storm-related amount reach an analyst?

On seven previously unseen filings, a check that required a direct quote sent **all seven proposals to review**. Four amounts were misattributed and three were supported. An earlier check that looked only for explicit objections would have advanced all seven. Neither reduced the analyst's workload while preserving the correct decisions on this set. [Source selection](holdout/source-selection.md) · [Per-case comparison](holdout/results.json) · [Method fixed before the test](https://github.com/timofey-petrov-spb/weather-disclosures/commit/2607d5c1208f03ed02806bffe3d800c5034cb7b3)

| Policy on the same seven supplied proposals | Supported advanced (of 3) | Unsupported advanced (of 4) | Sent to review |
|---|---:|---:|---:|
| Advance all proposals | 3 | 4 | 0 |
| Earlier joint-cause check | 3 | 4 | 0 |
| Require a direct, local quote | 0 | 0 | 7 |
| Manual review of every proposal | 0 | 0 | 7 |

### Three supported amounts the direct-quote check deferred

| Company | What the filing supports | Why the check deferred |
|---|---|---|
| Royal Caribbean | A $21m reduction in revenue from Dorian | The supplied excerpt named Dorian in one fragment and quantified “the hurricane” in another. |
| Playa Hotels & Resorts | $40.8m of cleanup and repair expenses from Fiona | The same passage also gave a separate $0.7m asset write-off. The rule required one amount per clause or sentence segment. |
| Penn National Gaming | $47.5m in upfront insurance payments for the Laura claim | The rule had no category for insurance recoveries. |

The other examples included a fee allocated jointly to two hurricanes, a revenue claim paired with an expense figure, a payment on a different insured event and an aggregate that included an unrelated contract. Each [source row](holdout/source-pack.json) links to the filing. The [reference](holdout/reference.json) explains the economic role of each figure.

The [Penn National claim timeline](Penn_Laura/README.md) follows the deferred $47.5m example across six original filings. You can compare the cash advance, receivable, cumulative property-damage receipts and business-interruption payments as of each SEC acceptance time.

On nine **development** proposals visible during design, the direct-quote check advanced two of four supported amounts and none of five unsupported amounts. The seven test proposals came from different issuers and three other storms. A separate source-selection pass fixed one filing-based assessment per proposal before either screen ran on them. Both sets were deliberately chosen to test difficult attribution decisions. These experiments start with a supplied amount, event and metric. They do not measure extraction from a complete filing. [Development comparison](development-results.json) · [Frozen screen and metrics](protocol.json)

An [input sensitivity check](Context/README.md) restored the continuous paragraphs from each original filing. All seven decisions stayed the same for both screens.

### Reproduce offline

From the repository root, run either command with Python 3.10 or later. Each prints the four policy counts and all case-level decisions. The scorer validates the method, source and reference fingerprints and the offsets of each accepted quotation.

```sh
python disclosure-study/Direct_Evidence/compare.py disclosure-study/Direct_Evidence/holdout
python disclosure-study/Direct_Evidence/compare.py disclosure-study/Attribution/holdout
```
