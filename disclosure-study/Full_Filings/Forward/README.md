# Hurricane Helene — chronological transfer check

Both frozen methods found **2 of 3 relevant filings** in seven later reports. Both hits were relevant and identified deferred costs for review with no Helene-only amount. The Kentucky docket overlay made no alerts in the later PPL reports. The missed Southern Company report points back to an event-specific accounting note without naming Helene in the new text.

## Corpus and methods

The seven documents are every primary SEC 10-Q or 10-K accepted from April 1 through July 31, 2025 inclusive, Eastern time, from the four parent CIKs in the [original replay](../README.md). The window was set independently of filing content. The second-quarter Dominion report was accepted August 1 and is outside this window. These are new documents from the same issuers and same storm. [Window definition](window.json) · [Manifest with complete filing and SEC index links](filing-manifest.json)

| Filing and period | Manual assessment | Both methods |
|---|---|---|
| [PPL 10-Q · Mar 2025](https://www.sec.gov/Archives/edgar/data/922224/000092222425000017/ppl-20250430.htm) | January 2025 ice and snow storm, plus unassigned cost balances | No lead |
| [Southern 10-Q · Mar 2025](https://www.sec.gov/Archives/edgar/data/92122/000009212225000042/so-20250331.htm) | 2024 unbilled transmission charges with a source-specific link to Helene recovery | **Miss** |
| [Dominion 10-Q · Mar 2025](https://www.sec.gov/Archives/edgar/data/715957/000095017025061558/d-20250331.htm) | Virginia weather costs without Helene attribution | No lead |
| [AEP 10-Q · Mar 2025](https://www.sec.gov/Archives/edgar/data/4904/000000490425000061/aep-20250331.htm) | Explicitly includes Helene in additional deferred costs proposed for securitization | Review lead |
| [AEP 10-Q · Jun 2025](https://www.sec.gov/Archives/edgar/data/4904/000000490425000141/aep-20250630.htm) | Repeats that proposal and updates the hearing status | Review lead |
| [Southern 10-Q · Jun 2025](https://www.sec.gov/Archives/edgar/data/92122/000009212225000076/so-20250630.htm) | General restoration costs and a regulatory recovery window with no specific amount or component identified as Helene | No lead |
| [PPL 10-Q · Jun 2025](https://www.sec.gov/Archives/edgar/data/922224/000092222425000034/ppl-20250630.htm) | January 2025 storm and unrelated or unassigned cost lines | No lead |

The separate manual assessment reviewed mentions of Helene, weather and restoration passages, and any matching dated source the report identifies. One reviewer assessed the later filings with the original relevance definition before running the score. The two AEP positives concern the same proposal, so they are dependent observations. [Manual labels and source anchors](manual-reference.json)

## Results

| Frozen method | TP / FP / FN / TN | Precision | Recall |
|---|---|---|---|
| Name only | 2 / 0 / 1 / 4 | 2/2 | 2/3 |
| Name plus Kentucky docket alias | 2 / 0 / 1 / 4 | 2/2 | 2/3 |

Southern's March-quarter report, [accepted April 30 at 21:36:57 UTC](https://www.sec.gov/Archives/edgar/data/92122/000009212225000042/0000092122-25-000042-index.htm), describes unbilled open-access transmission tariff charges from 2024 and identifies a specific section of its prior 10-K for those charges. The [annual note](https://www.sec.gov/Archives/edgar/data/92122/000009212225000018/so-20241231.htm) explicitly identifies the charges as part of Helene restoration costs. Its $30m figure belongs to that earlier note. The $231m in the quarterly filing covers Georgia Power's entire contract asset balance. This is a relevant disclosure for discovery and a case for withholding a fresh dollar figure.

AEP's first in-window lead was [accepted May 6 at 14:13:35 UTC](https://www.sec.gov/Archives/edgar/data/4904/000000490425000061/0000004904-25-000061-index.htm). The nearby $117.9m relates to a period before Helene. Rejecting that amount still leaves a valid lead for researching the multi-storm proposal. These timestamps denote SEC acceptance in the simulation. Earlier acceptances are covered by the original panel.

The later window tests that the dated PPL alias does not trigger on the January 2025 storm. It contains no later relevant PPL item, so it offers no estimate of the alias's recall on new positives. Neither method was changed after reviewing these filings. The Southern miss suggests evaluating cross-report references in a future, independently labelled sample.

## Reproduce

From the [full-filing replay directory](../README.md), run the same code and rules with `--forward` to select this corpus:

```sh
python replay.py --forward
python replay.py --forward --alias
python replay.py --forward --as-of 2025-05-07T00:00:00Z
```

To reproduce the published scores without a download, add `--recorded` to the commands above. To rerun the text search, restore the pinned SEC documents first using `--forward --restore` and an identifying contact. See the [restoration instructions](../README.md#reproduce-the-replay), [baseline results](baseline-score.json) and [alias results](alias-score.json).
