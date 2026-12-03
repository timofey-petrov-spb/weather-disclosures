# Can an SEC filing reader tell which loss measure changed?

Travelers printed the same number in the *incurred* and *estimated ultimate* columns of its catastrophe tables. Everest put the single-storm amount in management's discussion and the information needed to identify its reinsurance basis in a separate note. In a preceding test the automatic reader missed both comparisons. This study revisits those failures and tests the resulting rules on original filings without supplying a row, a note number, a prior answer or a target amount. [Previous results](../README.md) · [Frozen method](freeze.json) · [Evaluation design](protocol.md)

| Evaluation, one decision per pair | Full numerical and financial matches / supported pairs | Correctly withheld noncomparable pairs | Pairs sent for review |
|---|---:|---:|---:|
| Six previously examined insurers, 2021/22 (development) | 2/4, up from 0/4 | 2/2 | 4/6 |
| Six new registrants in original 2005/08 reports, primary freeze | 0/4 | 2/2 | 6/6 |
| Same two insurers in 2022, primary freeze before reviewing the failures | 0/2 | — | 2/2 |
| Same two 2022 pairs, after adapting to the footnote and layout (development) | 2/2 | — | 0/2 |
| Four other registrants in 2022/24, independently selected modern test, final freeze | 0/3 | 1/1 | 4/4 |

The four repairs are source-verified examples for two insurers and two hurricanes. On the final modern test, search exposed the independently marked number in **6/6 positive filings**, yet automatic comparisons still required review. [Score every arm](results.json) · [Verify the six access positions](modern/access.json) · [Primary freeze](https://github.com/timofey-petrov-spb/weather-disclosures/commit/41ecfc3) · [Final freeze](https://github.com/timofey-petrov-spb/weather-disclosures/commit/b8541cc)

## Two repairs on previously studied filings

| Insurer and reference measure | Source chain used by the program | Check on a modified copy |
|---|---|---|
| Travelers, Ida. Before-tax incurred losses after reinsurance, excluding the unallocated underlying property aggregate catastrophe excess-of-loss treaties. **$425m → $417m** (−$8m). | Locate Ida in the 2021 accident-year group. Follow the nine-month or full-year incurred-loss header to the exact cell and read the linked footnote. The quarter, nine-month period and ultimate estimate all display 425 in September. | Replacing the ultimate estimate with 901, or the quarterly amount with 902, leaves the current incurred value alone. Changing the incurred cell to 318 changes the answer. Replacing the accounting footnote with a gross-loss definition sends it to review. [September report](https://www.sec.gov/Archives/edgar/data/86312/000008631221000042/trv-20210930.htm) · [Annual report](https://www.sec.gov/Archives/edgar/data/86312/000008631222000013/trv-20211231.htm) |
| Everest Re, Ida. Consolidated net catastrophe losses within incurred losses and loss-adjustment expenses. **$463m → $460m** (−$3m). | Read the storm and its amount together. Check the current-year catastrophe subtotal, the consolidated operating total and the independent reserve or reinsurance note for the same period. In September, $5,571.9m of incurred losses and expenses reconciles to $5,571,861 thousand. The year-end reinsurance note reports $7,391,253 thousand net, consistent with the $7,391.3m operating total. | Changing Ida alone changes the answer. Altering a neighboring storm leaves it intact. Breaking the subtotal, note or consolidated operating amount sends the case to review. [September report](https://www.sec.gov/Archives/edgar/data/1095073/000109507321000035/re-20210930.htm) · [Annual report](https://www.sec.gov/Archives/edgar/data/1095073/000109507322000005/re-20211231.htm) |

On the preceding six-insurer panel the two new channels raised the automatic result from **0/4 to 2/4 supported comparisons**. The column rule recovered Travelers, the note rule recovered Everest, and neither recovered Selective or Progressive. The two pooled controls remained in review. On four earlier regression panels the new version preserved all eight supported comparisons and withheld all four controls. All of these cases had been seen. The source verifier reopened 239 evidence entries across 20 released filing dates. It also checked three substitutions where the neighboring cell contained exactly the same dollars but measured a different quantity or period. [Original-HTML development verification](development-evidence.json) · [Tests on altered reserve notes](reserve-controls.json)

## Independent tests on other insurers

The first roster contained original fiscal 2005 and 2008 filings. The frozen rules referred **all six pairs**, missing **all four** supported revisions or repeats. They correctly withheld the two combined Gustav/Ike figures. The source answers (USD millions) were Allied World 62 → 99, AXIS 355 → 377, Hanover 184.1 → 216.8 for loss alone, and Horace Mann 13 → 13 after reinsurance. For Hanover, adding separately reported adjustment expenses changes both endpoints. All 12 documents predate inline XBRL. In seven of the 12 filings the local model's evidence filters supplied no selectable money expression, and the 1.5B model released no comparison. Three of its responses reached the output-token limit without valid JSON. [Six cases with sources](historical/source-notes.md) · [Per-filing diagnostics](historical/diagnostics.json) · [Sealed predictions](historical/decision-seal.json)

The four numerical source pairs in the historical test were identified by an independent source reading; the program returned no amounts. A zero count of incorrect releases therefore provides no estimate of precision among released numbers. The six registrants were new to the paired benchmark, with earlier screening, single-report work and shared corporate history documented in the [overlap record](historical/prior-overlap.json).

In the **modern test**, all eight original reports contained inline XBRL. The source selector screened 31 issuer-year positions and enrolled three supported pairs and one control. The original freeze, the final extensions and the separately run local model all referred every pair. The six target amounts appeared at the exact annotated positions in the packets. Four also became selectable dollar amounts. At Hartford the footnotes show the numbers as *$104* and *$121*. Their millions scale comes from the surrounding table and filing, so the model's strict text-unit filter offered neither. At Hamilton the interim $33.9m also appears as a reserve balance. For Berkshire the GEICO segment remains comparable after the Alleghany acquisition changes the group perimeter. Those distinctions are essential to interpreting a match. [Eight filings with definitions](modern/source-notes.md) · [Source positions and eligible money expressions](modern/access.json) · [Modern decisions](modern/decision-seal.json)

| Modern issuer | Comparable loss series in USD millions | What an analyst must resolve |
|---|---|---|
| Berkshire Hathaway · Ian | GEICO, approximately 600 → 400 | Segment perimeter and estimated losses including loss-adjustment expenses. |
| The Hartford · Helene | Consolidated P&C, 104 → 121 | Table-scale inheritance. Assumed reinsurance components of 8 and 20 are already included. |
| Hamilton · Helene | Consolidated current-year loss and expenses, 33.9 → 52.6 | Incurred operating losses and reserve balances can share the same number. |
| White Mountains / Ark · Ian | Pure-loss comparison withheld | The 51 → 44 series also includes reinstatement-premium adjustments. |

All ten registrants in the two new cohorts were new to this paired task. All 20 source documents were new to scoring, although some had been screened or their issuer had appeared in other work. Each roster had a stopping rule. These selected cases cannot establish industry-wide accuracy. A separate local Qwen2.5 1.5B Q4_K_M was run on both new cohorts and added no numerical comparison. The optional 8B weights did not arrive within the preregistered 15-minute window. No 8B score is reported. [Selection and stopping rule](modern/selection.md) · [Modern overlap clarification](modern/overlap-clarification.json) · [Model runtime](model-runtime.json)

## What changed in 2022 at the same two companies?

The independent source reading found a decline from $326m to $227m for Travelers' Hurricane Ian incurred losses. The initial freeze referred this pair. It selected the year-end incurred cell, but the interim row said *Hurricane Ian (2)*. That footnote matters: PCS designated a storm period ending October 1, while the company explicitly counted only losses through September 30. After opening the case, a narrow extension required the uniquely matching note, storm and reporting cutoff before using the underlying column. It recovered a −$99m revision and refused a counterfactual October 1 accounting cutoff. The endpoint remains tied to the original marked row. [Annual and interim sources](later_year/source-notes.md) · [Follow-up design](cutoff-design.md)

Everest's 2022 original reports contain a $700m and a $699m Ian estimate. The original freeze established neither pair of endpoints. In those reports parts of the statements and notes are laid out with individually positioned HTML elements. The annual note also rounds its direct, assumed and ceded components separately to whole millions. The consolidated net value is $8,100m, while direct plus assumed less ceded, evaluated at the centers of the displayed intervals, gives $8,101m. The final extension reconstructs the positioned rows and compares intervals implied by the stated reporting precision. It found the $700m and $699m storm values and retained the catastrophe-bond recovery exception. The four selected amounts for Travelers and Everest were reopened at the [independently marked source locations](later_year/filing-proofs.json). The two 2022 observations had been used for a different, single-report task and are development for changes made after opening them. [Four-document overlap](later_year/prior-overlap.json) · [Independent source anchors](later_year/source-audit.json)

## Reproduction

The archive can be replayed offline with Python 3.10 or later. Extracting from the original SEC HTML additionally requires lxml. Each source manifest records the original URL, accession, accepted time and SHA-256. From this directory use:

```text
python replay.py --check
python predict.py modern/source-pack.json --raw-dir raw --contact "Your name your-email@example.org" --output primary.json
python cutoff.py modern/source-pack.json --raw-dir raw --base primary.json --output final.json
python diagnose.py modern --raw-dir raw --check
python diagnose.py modern --raw-dir raw --access --check
python verify_endpoints.py --runs development --raw-dir known-raw --check
python test_incurred.py --archive known-raw
python test_reserve.py --archive known-raw
python test_footnote.py --archive ian-2022-raw
python test_reserve_layout.py --manifest later_year/source-pack.json --raw-dir ian-2022-raw
```

For the first two commands that extract data, place the indicated cohort's original filings in `raw`. The identifying contact optionally downloads missing files in the primary command. The source verifier and development tests expect the original documents of their respective panels. The stricter column and note checks operate on complete filings. The optional local model consumes separately generated passages. Its quote validation and outcome scoring can be replayed without loading a model.
