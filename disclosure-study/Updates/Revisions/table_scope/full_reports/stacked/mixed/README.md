# From a storm name to a comparable dollar amount

The preceding full-report method missed both comparable pairs in a three-insurer panel. Those filings became development data. The revision reads attributed losses from narrative and distinguishes the dollar column inside a group headed “Total” from the percentage column beside it. All input is complete, original filing HTML or SGML. The four source anchors used for evaluation were kept outside the reader. [Pre-specified evaluation](protocol.md) · [Frozen method and fingerprints](freeze.json)

| Insurer and evidence route | Interim observation | Annual observation | Signed change |
|---|---:|---:|---:|
| IPC Holdings · net losses, in text | $106.0m, quarter to Sept 30, 2008 | $160m, year to Dec 31, 2008 | +$54.0m |
| Odyssey Re · consolidated losses and LAE, in the dollar subcolumn | $123.2m, nine months to Sept 30, 2008 | $143.8m, year to Dec 31, 2008 | +$20.6m |

The IPC paragraph reports $98.5m of net losses and loss adjustment expenses for the whole quarter. Its next sentence assigns $106m to Ike and $3.7m to Gustav. Favorable development on other events can take the quarterly total below the amount attributed to Ike. The program binds the amount to the named storm, locates the reporting period, checks the measure, consolidated scope, currency and gross/net basis, and retains the exact offsets. A later sentence explicitly assigns $160m net to Ike for the year. [IPC 10-Q](https://www.sec.gov/Archives/edgar/data/909815/000119312508223011/d10q.htm) · [IPC 10-K](https://www.sec.gov/Archives/edgar/data/909815/000119312509040990/d10k.htm)

In Odyssey's nine-month table the final pair of cells is **$123.2m and 7.8%**. The annual pair is **$143.8m and 7.0%**. The percentages use net premiums earned as the denominator. The reader follows the dollar heading under the consolidated group and checks the four division amounts. To establish net basis it reconciles the total incurred expense line to the independently labelled net reserve table, allowing for the displayed rounding. The nine-month reconciliation is $1,181.4m against $1,181.388m, and the annual reconciliation is $1,508.7m against $1,508.725m. [Odyssey 10-Q](https://www.sec.gov/Archives/edgar/data/1137048/000090956708001125/o42291e10vq.htm) · [Odyssey 10-K](https://www.sec.gov/Archives/edgar/data/1137048/000113031909000109/o53536e10vk.htm)

## How much did each change contribute?

| Policy, applied to the same three familiar pairs | IPC exact | Odyssey exact | Transatlantic | Pairs needing an analyst |
|---|---|---|---|---:|
| Prior hierarchical reader | Miss | Miss | Correctly withheld | 3 |
| Prior reader + narrative | Yes | Miss | Correctly withheld | 2 |
| Prior reader + grouped dollar columns | Miss | Yes | Correctly withheld | 2 |
| All channels | Yes | Yes | Correctly withheld | 1 |

Transatlantic's published loss amounts combine multiple natural disasters, precluding a standalone comparison for Ivan. On the six older pairs, the combined method preserved all four previously supported revisions and withheld both noncomparable pairs. The four numerical endpoints at IPC and Odyssey reopened at the source-reviewed passages and cells. [Full predictions and source locations](ipc_odyssey-run.json) · [Three prior Laura pairs](laura-run.json) · [Three earlier Katrina and Ike pairs](reopened-run.json)

Fifteen checks on the two familiar companies' full reports verified what happens if one number, storm or heading changes. Replacing the neighboring Gustav figure left IPC's Ike result intact. Reducing the annual IPC figure to $90m changed the signed revision to −$16m. Changing Odyssey's annual percentage to 43.1 did not change the dollar result; swapping the dollar and percentage entries sent the pair to review. These are controlled examples, not additional insurers. [Checks and observed outcomes](stress-results.json)

## Transfer after the freeze

The selection reviewer screened 32 issuer-years with original quarterly and annual reports, following an ordered register. Three additional registrants were enrolled without using program output. The cases deliberately include two companies with comparable figures and a real pooled control. The predictor was fixed in [commit 94a419e](https://github.com/timofey-petrov-spb/weather-disclosures/commit/94a419e338297a356d6fe690ecb7587521bd123e). Neither positive involves Ike. The issuer-level and corporate-family overlap checks, along with every screening disposition, are published. [Register](transfer/selection.md) · [Screening log](transfer/screening-log.json) · [Source readings and direct SEC links](transfer/source-notes.md)

| Pair | Reference in the two original filings | Combined reader |
|---|---|---|
| Blue Capital Re · Irma | $35.7m for nine months to $36.6m for the year, +$0.9m. The amounts reflect a specified BW retrocessional recovery. The annual table places a different year and event on the same row. | Missed. The table organizes amounts by period and relies on a preceding recovery note; it lacks the division and dollar/ratio arrangement read by the new channel. |
| James River · Ian | $5.0m net for nine months and for the year, a repeat. The comparative period also contains $5.0m, but for Ida. | Missed. The dollar amount, loss concept and event occur in a word order the narrative grammar does not cover. The same number also appears at segment and company levels. |
| Third Point Re · Irma | $5.3m is a catastrophe aggregate. The figure above $100bn concerns industry losses. A standalone own Irma comparison was unavailable. | Correctly withheld. |

All four policies generated zero candidates on both sides of all three pairs. The failure happened when reading the individual documents, before matching dates or subtracting values. Final score: **0/2 comparable pairs exact, 0 wrong releases, 3/3 referrals**. Numerical precision among releases is undefined. All six original byte digests, filing times and 30 reference spans were checked. [All channel outputs](transfer-run.json) · [Source coordinates, competing measures and periods](transfer/source-audit.json)

## Could an analyst reach the evidence?

After scoring the automatic method, we ran the earlier unchanged passage search on the four filings with independently marked amounts. In document order the first three suggested passages displayed the target in **4/4 filings** (12 passages total). Their one-based positions were 3 and 3 for Blue Capital, 2 and 3 for James River. Financial-relevance ranking under the same budget also displayed **4/4**. Its second annual James River suggestion was the company-wide narrative statement of the $5m loss, an equivalent source for the figure in the annual footnote. Crediting only the footnote would undercount the ranked policy. On the earlier Flagstone and EMC filings, the same document-order rule had displayed **0/4**. This additional comparison was selected after the primary test; it measures access to marked source figures in these positive documents. The Blue Capital row still needs its table header and the preceding note to establish the reporting period, units and recovery basis. It provides no automatic revision claim or time-saved estimate. [Twelve suggested passages and reference coordinates](review-results.json) · [Earlier four-filings test](../review/README.md)

## Reproduction

From this directory, the first command verifies the method fingerprint and recomputes results from the archived candidates without external libraries. To run on original bytes, use Python and lxml; a contact identifying your SEC requests is needed only for downloads. Running the local loss reader requires no model API. The four policies use the same filing order and signed-difference rule.

```text
python experiment.py transfer --check
python experiment.py transfer --raw-dir raw --contact "Your name your-email@example.org" --check
python experiment.py ipc_odyssey --raw-dir raw --contact "Your name your-email@example.org" --check
python verify_run.py ipc_odyssey --raw-dir raw
python stress.py --raw-dir raw --check
python transfer/verify_reference_sources.py --archive raw
python review_transfer.py --raw-dir raw --check
```
