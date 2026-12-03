# Does the table comparison transfer to Hurricane Laura?

All three methods sent all three pairs to review. Reading the original filings confirmed two changes in reported storm losses and one case where the annual figure covered several storms. All six filings were new to this comparison. Cincinnati and RenaissanceRe had appeared in development. National Security Group was a new issuer with a different layout. The [selection plan](selection.md) was fixed before collecting the cases. The [table rule](../freeze.json) and its [scope checks](../guard-freeze.json) were frozen before either received these inputs.

| Issuer | What the two reports establish | Why the guarded method withheld a comparison |
|---|---|---|
| Cincinnati Financial | Net incurred loss on the Laura row fell from $46m for the first nine months of 2020 to $45m for the full year. | The business heading omits the word “Results” expected by the rule. The later table supplies its period as a year heading. |
| National Security Group | Gross reported loss and adjustment expenses in the property and casualty segment rose from $11.476m to $18m. | The scale is printed as “($ in thousands)”. The event is listed by code 2050, identified as Laura in the text, and the column reports gross losses. The method stopped at the scale check. Its existing layouts also lack this gross-loss row. |
| RenaissanceRe | The quarterly column covers Laura. The annual column groups third-quarter weather events, including Laura and Sally. | The change in storm coverage makes a Laura-only comparison unsupported. |

[Six original SEC reports and table locations](source-notes.md) · [Frozen cases](source-pack.json) · [Reference judgments](reference.json) · [Decisions, evidence and exact counts](results.json)

Two separate, research-assisted readings of the original reports agreed on all three statuses, both amounts and gross/net treatment wherever a comparison was supported. The second reader had access only to the inputs and original reports. [Second reading](second-review.json)

The versions each produced zero exact comparisons out of the two supported changes, zero incorrect numerical assertions and a queue of three. An always-review policy leaves the same queue. Even after an analyst has located a cell, the meaning of its heading can be expressed differently across reports. These figures describe selected cells for one storm. They provide no estimate of the workload or accuracy across SEC filings as a whole. A change in the reported incurred amount between a quarterly and an annual filing also has a different meaning from a change in management’s ultimate loss estimate.

The next experiment would keep the reporting period, business scope and event-code definition together when identifying a table cell. The six Laura filings can then serve as regression cases. A different event and previously unused filings are needed to measure transfer after that change.

That [full-filing experiment](../full_reports/README.md) has since been run. It starts with the original HTML and identifies both the catastrophe code and the dated money column. The three pairs on this page became development cases for that experiment.

```sh
python disclosure-study/Updates/Revisions/table_scope/transfer.py --check
```
