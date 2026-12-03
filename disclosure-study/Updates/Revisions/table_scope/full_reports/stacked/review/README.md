# Can a reviewer reach the right passage?

A reader referred to a full filing still has to find the sentence or cell that states the right amount. We tested the first three suggested passages on four complete reports from Flagstone Re and EMC Insurance Group. Each had a pre-specified dollar amount and source location. The reader received only the event name and the original document. The references were selected separately. Successful retrieval requires that the exact source amount is visible inside a returned passage at a source-approved location. This experiment makes no automatic accounting or revision claim. [Frozen design](protocol.md) · [Sources, scope and acceptable passages](panel/source-notes.md)

| Policy | First passage contains target | Target in first three | Both filings in a pair have a hit | Passages returned |
|---|---:|---:|---:|---:|
| Document order | 0/4 | 0/4 | 0/2 | 12 |
| Ranked using storm and financial context | 0/4 | 0/4 | 0/2 | 12 |

These are measured against the designated source passages. Each had a 540-character reading budget. Negative findings apply to these two selected companies, previously unscored as pairs. Prior mention of the companies, candidate downloads and corporate relationships are recorded in the [selection and overlap notes](panel/source-notes.md). Source selection targeted positive endpoints and does not support a false-positive or population estimate.

## What changes when the analyst can see every mention?

After opening the failures, we built a diagnostic that exposes a separate window for each mention of Ike in an eligible paragraph or row, retaining original document order and cap per window. Overlapping windows with the same starting offset within a source unit are deduplicated. There is no gold amount in this search. The reference locations are used only for scoring. The analyst can print any filing’s list with the command below.

| Filing | Manually designated value | Rank of first window showing it | What failed under the three-passage budget |
|---|---|---:|---|
| Flagstone, quarter | $129.6m | 9 of 12 | Higher-ranked paragraphs did not include the designated reinsurance-segment source. |
| Flagstone, year | $158.4m | 10 of 13 | Competing business and catastrophe discussions filled the shortlist. The annual passage gives less basis detail than the quarterly passage. |
| EMC, quarter | $3.407m | 3 of 4 | Ranking put the correct paragraph second. Its displayed window ended before the relevant amount. |
| EMC, year | $3.185m | 3 of 5 | The correct paragraph ranked third, but the amount lay outside the displayed window. Both filings pair two hurricanes with two figures using 'respectively'. |

All four source amounts become visible across 34 windows when every window is available. The company, date, segment and meaning of each amount remain the analyst’s responsibility. This is a post-hoc diagnosis on the same four filings; it has not been validated on another panel. Analyst reading time was not measured. [Exact outputs and snippets](results.json) · [Occurrence counts and source ranks](concordance-results.json)

From this directory, the first command recalculates both metrics offline from the archived passage lists. Restoring from the original documents requires Python and lxml.

```text
python evaluate_access.py --check
python evaluate_access.py --raw-dir raw --contact "Your name your-email@example.org" --check
python panel/verify_reference_sources.py --archive raw
python concordance.py --raw-dir raw --check
python concordance.py --raw-dir raw --show 0001140361-08-024738
```
