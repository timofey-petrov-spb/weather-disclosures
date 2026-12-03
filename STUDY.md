# What could a filings analyst have known after a hurricane?

**Timofey Petrov · Hurricane Disclosures · December 2026**

A hurricane can interrupt operations immediately. The filing that identifies a disruption, the first public estimate of its cost, and the filing that revises the estimate can arrive on three different dates. This study asks which of those observations an analyst can recover from public records, with enough evidence to defend each number.

## Research design

The source of the event and time is a US National Hurricane Center bulletin. SEC acceptance timestamps determine when each filing enters the historical record. The unit changes with the question. A search result is one filing to open. An extraction is one financial observation with its supporting text or cell. A revision requires two dated observations from the same registrant concerning the same event, business scope, loss measure and accounting basis.

We use SEC HTML as published, including press-release exhibits in the Ian experiment. In the full-report insurance tests the program receives an event name, filing metadata, and the two primary documents. It has to find the evidence itself. The fixed-watchlist replay also has to obtain the eligible filings from the submissions index and form its own consecutive pairs. Accession, acceptance time, source URL and byte digest are retained for each original. The recorded acceptance time measures when EDGAR received the document. Web publication latency, intraday trading availability and times at which an analyst actually read a filing were not observed.

The reference for a numerical change includes both endpoints and the accounting interpretation. We check the sign as later minus earlier. For a table we also retain the displayed value, column, period, scale and location in the original document. Alternatives such as after-tax earnings impact, ceded recoverables and claim counts are financially meaningful quantities with different definitions. When the evidence does not establish a comparable pair, the desired output is a referral to an analyst.

## What changes the answer?

| Analyst's question | Unit and evidence | Finding |
|---|---|---|
| Did search surface the relevant documents? | Seven later periodic reports from four utilities following Helene | Two of three relevant filings surfaced. Both alerts were relevant. The miss referred back to a note from a prior period. [Forward search](disclosure-study/Full_Filings/Forward/README.md) |
| Could we get to the estimate sooner? | Three early Ian 8-Ks, their exhibits and the corresponding periodic filings | Two policies generated the same three alerts. Reading exhibits first reached all three documents containing the selected evidence. Stopping at a primary-form hit reached two. Universal's gross estimate of about $1bn preceded its 10-Q by 21 days, 23 hours and 18 minutes. [Dated evidence and read cost](disclosure-study/Updates/Early/README.md) |
| Can an event-specific amount be attributed to the issuer? | Twelve selected excerpts on Florence and Michael, eight with a target impact | A local language model with an evidence check returned three of the eight target impacts. All three matched the reference, and nine excerpts went to review. A rules baseline incorrectly attributed Pyxus's entire $63.5m segment sales decline to Florence. The filing also identified tariffs. [Cases and methods](disclosure-study/External/README.md) |
| Does the amount mean the same thing on both dates? | Original HCI periodic filings concerning Ian | A $970m gross estimate became $847.5m after scaling the 10-K's thousands-of-dollars column. The difference is −$122.5m. A change in the company's estimate is distinct from a cash payment. [Source and arithmetic](disclosure-study/Updates/Revisions/README.md) |

These experiments have different inputs, targets and selected populations. Combining their numerators would hide which part of the task failed.

## Reading two reports without supplied excerpts

A row can name the hurricane, contain a code defined in a different paragraph, or inherit its meaning from a section heading. A column can span several business units; a total can combine storms. The original full-report reader recovered Cincinnati's Laura total ($46m to $45m net) and National Security Group's code 2050 ($11.476m to $18m in gross reported losses and adjustment expenses). On its next three insurers, it missed both supported changes. That panel became development data for the hierarchical reader. It can therefore measure a repair and a regression but cannot establish transfer for that reader. [First frozen method and errors](disclosure-study/Updates/Revisions/table_scope/full_reports/README.md)

The new comparison fixes the old and revised methods and evaluates a third policy that always refers a pair to an analyst. A released pair must match both USD amounts, the loss basis, the change status and the signed difference. A wrong release includes both incorrect numbers and a number issued on an incomparable pair. We report how many comparable pairs the system missed and the total size of the review queue. This makes the cost of a cautious system visible. [Evaluation design](disclosure-study/Updates/Revisions/table_scope/full_reports/stacked/protocol.md)

## Results on unfamiliar insurers

| Six original documents in each panel | Supported comparisons | Both endpoints exact, earlier → revised method | Unsupported or incorrect releases, revised method | Pairs requiring review, revised method |
|---|---:|---:|---:|---:|
| Original Laura examples | 2 | 2 → 2 | 0 | 1 of 3 |
| Reopened Katrina and Ike examples (development) | 2 | 0 → 2 | 0 | 1 of 3 |
| Three additional registrants (transfer test) | 2 | 0 → 0 | 0 | 3 of 3 |

The two repaired cases are United Fire’s Katrina losses ($15.750m to $178.193m) and Validus’s Ike losses ($183.372m to $260.567m), each net of reinsurance. The revised method closes the specific defects found in development. It passes 26 predefined checks on four familiar originals, including conflicting copies of a total, changed scale and adjacent premiums. On the additional three registrants the number of incorrect releases was zero because no numerical pairs were released. IPC states its $106m and $160m Ike losses in prose. Odyssey Re reports $123.2m and $143.8m in both narrative and tables; its 'Total' header covers separate dollar and percentage columns. Both methods also withheld the pooled Transatlantic figures for Ivan. [Panel results and source excerpts](disclosure-study/Updates/Revisions/table_scope/full_reports/stacked/README.md)

The new registrants were selected using a roster and ordered screening rule before either method ran on the panel. None of their CIKs appeared in earlier scored revision pairs. IPC’s two documents had previously been downloaded during candidate screening, and IPC was subsequently acquired by Validus. Both positive pairs concern Ike, already used in development. Separate source selection and positional verification strengthen the audit, although a second independent financial expert has not adjudicated every judgment. [Screening record and overlap](disclosure-study/Updates/Revisions/table_scope/full_reports/stacked/unseen/source-notes.md)

## A dated run from event to revision

Before Ike, United Fire had publicly listed its regional office in Galveston. NHC’s September 13 advisory put the eye moving inland across Galveston–Houston. A quarterly report subsequently confirmed that the office closed for three weeks. These three primary records distinguish exposure known before the event, physical disruption reported later, and the still-separate question of insurance claims. [Pre-event asset, bulletin and post-event closure](disclosure-study/Updates/Revisions/table_scope/full_reports/stacked/watchlist/README.md)

For a fixed watchlist of three insurers, we reconstructed every original periodic report accepted between advisory 49 and April 1, 2009, then paired consecutive filings by registrant. Six reports yielded three decisions. One second before 19:10:10 UTC on February 27, only the Platinum decision was available. At 19:10:10, the Validus annual report supported a +$77.195m change in group-wide net losses and loss expenses, 167 days and 10 hours after the bulletin. The interim United Fire and Platinum figures combine Gustav and Ike, so the two other pairs went to review. The analyst can replay that boundary without seeing later filings. The Validus filings are familiar development documents. [As-of timeline, source evidence and reproducible commands](disclosure-study/Updates/Revisions/table_scope/full_reports/stacked/watchlist/README.md)

## The cost of referring a case to an analyst

Using two other registrants, we tested whether a reviewer could reach a separately specified amount from at most three excerpts per filing. A frozen storm-and-financial-language ranking and a document-order baseline both missed all four targets in four filings. At EMC, the ranked list actually selected the right paragraph twice. Both excerpts ended before the amounts paired with Gustav and Ike. At Flagstone, the designated reinsurance-segment evidence did not reach the ranked list. The endpoint test concerns source access; the annual Flagstone passage does not itself settle whether its amount shares the interim gross basis.

As a post-hoc diagnostic we exposed a short window around each separate mention of Ike. The marked figures appeared at windows 9 of 12 and 10 of 13 at Flagstone; both EMC figures appeared at window 3, in lists of four and five. Opening all 34 windows would make all four marked figures available to a human. This records a reading workload in passages, not elapsed minutes or automatic loss recovery. Its transfer to other firms has yet to be measured. [Ranked results, source windows and reproducible commands](disclosure-study/Updates/Revisions/table_scope/full_reports/stacked/review/README.md)

## Interpretation and limits

A quarterly loss and an annual loss can use the same event name and currency while describing different businesses or loss concepts. A formally correct subtraction after the wrong join can be more costly than sending an analyst back to two documents. The claim that a decision is auditable rests on whether another reader can retrieve the original filing, locate the exact cells and reproduce the economic interpretation. The small selected panels do not establish population accuracy, and the absence of an unsupported release in a panel is an observation with a denominator.

Two financial question-answering studies motivate the treatment of evidence. Zhu et al. (2021) connect financial table cells with the surrounding text in TAT-QA. Chen et al. (2021) supply expert questions and gold reasoning programs in FinQA. Here the analyst also has to discover the documents, respect their publication sequence and decide whether two filings support the same loss concept. The tasks and scores are consequently reported separately. [TAT-QA](https://aclanthology.org/2021.acl-long.254/) · [FinQA](https://aclanthology.org/2021.emnlp-main.300/)

The public record covers reported exposure, subject to issuer materiality and voluntary disclosure. An issuer selected because it filed a useful number says little about firms that never disclosed one. No geographical watchlist is inferred in the Ike run. The available evidence also cannot attribute returns or estimate all economic losses from a storm. A stronger population test would lock an exposure-based roster, include firms without reported losses, search releases and amendments alongside periodic filings, and have two financial readers label the outcomes independently before running the frozen method.
