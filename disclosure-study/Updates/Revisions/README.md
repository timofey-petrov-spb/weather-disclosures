# Did the insurer revise its storm loss estimate?

HCI's quarterly report put gross Hurricane Ian losses at **$970,000,000**. Its annual note printed **$847,500**, under a heading that specified thousands of dollars. Both amounts include loss adjustment expenses. On the six original HCI and Universal filings, the new comparison recovered **HCI's $122.5m downward revision** and the **repeat of Universal's approximately $1bn estimate**. These were known development cases. [HCI quarterly report](https://www.sec.gov/Archives/edgar/data/1400810/000095017022023815/hci-20220930.htm) · [Annual note 14](https://www.sec.gov/Archives/edgar/data/1400810/000095017023007271/hci-20221231.htm) · [Full-filing output and block locations](full-results.json)

**Follow-up on a second set of storms.** A scope-aware version recovered a second repeat on the known Ian pairs. It missed all three actual revisions in five new pairs from Helene and Milton. See the table cells behind the misses and the reason two identical $57m figures at Heritage cover different costs. [Five-pair test and filing links](scoped/README.md)

The [reliability audit](reliability/README.md) shows how the result changes when an issuer is removed and measures comparison time and the queue for manual review separately. The [table follow-up](table_scope/README.md) revisits two of the misses and [tests the frozen method on Hurricane Laura](table_scope/laura/README.md).

### What happened on other insurers?

A separate source-selection pass fixed seven passage pairs from six insurers. Each received the same question about comparable gross or net loss estimates. The original screen issued **one exact comparison**. Markel repeated **$850m of gross losses and adjustment expenses in its program services and fronting operations**. The result belongs to those operations. The rule withheld two other comparable pairs and all four pairs requiring review. The one revision in this test was missed. [Cases and SEC links](holdout/source-pack.json) · [All seven decisions](holdout/score.json) · [Method freeze](freeze.json)

| Test on supplied passages | Comparable reference pairs | Exact automatic comparisons | Incorrect automatic comparisons | Comparable pairs sent to review |
|---|---:|---:|---:|---:|
| Known HCI and Universal examples | 2 | 2 | 0 | 0 |
| Seven separately selected pairs | 3 | 1 | 0 | 2 |

Two misses explain most of the gap. Markel put the dollar amount **before** the description of net losses and adjustment expenses. Its $70m and $46.2m figures relate to the insurance segment; confirming that scope required reading the filing notes. Hagerty embedded the same $10m storm loss in descriptions of interim and annual results. A reporting-period change did not turn the storm estimate into a new loss. Four other pairs involved pooled catastrophes, open bounds or imprecise attribution. Sending all seven pairs to an analyst would have preserved them for review at the cost of making zero automatic comparisons. The earlier literal wording comparison produced zero revision alerts. [Reference and case reasons](holdout/reference.json) · [Second source reading](holdout/second-review.json)

For each exact comparison the scorer checks the status, gross/net basis, both dollar amounts, signed difference and literal evidence spans. Two separate assistant passes prepared source judgments without consulting each other's labels. They agreed on the status, basis and amounts for all seven pairs. One reader used the original financial notes to verify the Markel insurance segment. There was no independent human adjudication. This deliberately selected panel includes repeated issuer/document material; one accession also appeared in an earlier insurance study. It does not estimate industry-wide accuracy. [Selection protocol](holdout/selection.md) · [Evaluation design](design.json)

### Passage selection changes the result

The full-document search requests gross losses only. It starts with named-event paragraphs in the source files, takes a scale from an applicable notes heading or the printed amount, and compares candidate blocks for the same issuer. A conflicting or unresolved candidate keeps the pair in review. In the original six filings the search compared four consecutive reporting pairs. Two yielded the known gross estimates above, and two later pairs had no qualifying gross candidate. This run used the primary HTML without any reference labels or hand-picked money spans. [Document search](full_replay.py) · [Local unit and component evidence](development/source-selection.md)

The same gross-only search was also run on the **14 complete source artifacts** for the seven new pairs (13 distinct SEC accessions, including a rendered financial note and exhibits). **All seven went to review.** This includes the Markel gross repeat that succeeded when supplied with selected passages. Other pairs target net losses or review cases. The passage score therefore cannot be used to claim that the system discovered the same result in a new filing. [Document-by-document results](holdout/document-results.json) · [Document identities and checksums](holdout/source-checks.json)

### Reproduce

Use Python 3.10 or later from the repository root. The first two commands run offline and check the recorded results. The third compares the independent source judgments.

```sh
python disclosure-study/Updates/Revisions/score.py disclosure-study/Updates/Revisions/development --check
python disclosure-study/Updates/Revisions/score.py disclosure-study/Updates/Revisions/holdout --check
python disclosure-study/Updates/Revisions/agreement.py disclosure-study/Updates/Revisions/holdout
```

To recheck the complete documents, first restore the six periodic filings with the [Ian replay](../README.md). Provide your own identifying SEC contact when fetching missing files. Both commands verify fingerprints before using the source.

```sh
python disclosure-study/Updates/Revisions/full_replay.py --raw-dir ian-cache --check
python disclosure-study/Updates/Revisions/transfer.py --raw-dir ian-cache/revision-sources --contact "Organization contact@example.com" --check
```
