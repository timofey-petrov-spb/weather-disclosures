# Hurricane Helene disclosure extraction pilot

2 December 2026 · Hurricane Disclosures · Mila × MSCI Challenge 7

[Hurricane Ian: two insurers, early 8-K releases and later estimate revisions](Updates/README.md)

[Reproduce the published counts](reproduce.py) · [Test of 16 proposed storm-related amounts across two successive panels](Direct_Evidence/README.md) · [Reconstruction from continuous SEC paragraphs](Direct_Evidence/Context/README.md)

[Follow-up on nine Hurricane Beryl excerpts](Beryl/README.md)

Latest results cover [the full-filing search](Full_Filings/README.md), [its later reporting window](Full_Filings/Forward/README.md), [a table recovered from the complete CenterPoint annual report](CenterPoint_PDF/README.md), and [the final two-storm extraction test](External/README.md). The earlier transfer attempts are documented for [Irma](Irma/README.md) and [Harvey](Harvey/README.md).

We gave simple text rules and a small language model the same 12 excerpts from 11 SEC filings and exhibits across six non-insurance issuer groups. The question was whether either method could distinguish financial impact, operational disruption and cases that require review. The case mix deliberately included other storms, multi-storm totals and ordinary business disclosures. One reviewer fixed the reference labels before the run. [Source selection](source-selection.md) · [Frozen protocol](protocol.json)

| Result | Same-sentence rules | Qwen2.5-1.5B-Instruct |
|---|---:|---:|
| Exact graded fields, after validation | 5/12 | 3/12 |
| Exact records on excerpts with an impact to extract | 1/7 | 1/7 |
| Correct USD endpoints on financial excerpts, after validation | 1/4 | 0/4 |
| Responses passing the schema and quote check | 12/12 | 5/12 |
| Raw attempts to extract on review or ignore cases | 0/5 | 2/5 |

The exact match grades the action, the financial or operational category, the metric and both USD endpoints. For an extraction, the response must also contain a literal span from the supplied excerpt. Operational counts and the status of a monetary figure are described in the manual notes. The score does not test either field. [Rules scores](rules_score.json) · [Model scores](model_score.json)

## Cases that change the design

- **H03 · Store closures.** Ingles Markets reported four temporary store closures. The target storm was in the heading, and the closures appeared in the body. The model found the disruption. The rules missed it because the event and the effect were on different input lines. [Ingles Markets release filed with the SEC](https://www.sec.gov/Archives/edgar/data/50493/000143774924032481/ex_739634.htm)
- **H10 · A wrong dollar amount passed validation.** Duke Energy reported roughly 3.5 million impacted customers. The model proposed a financial impact of $35 million. Its cited span existed, and the numeric fields met the schema. Neither check verified that the text supported the dollar unit or the amount. [Duke Energy 10-K](https://www.sec.gov/Archives/edgar/data/1326160/000132616025000072/duk-20241231.htm)
- **H05 and H09 · Correct endpoints can coexist with incorrect records.** The model proposed the correct $1.5–1.9 billion Duke Energy restoration estimate and $55–65 million Ingles Markets revenue estimate. Its cited text failed the literal-span check in both cases. It also labelled the lost revenue as a financial loss in H09. Three of the four raw financial responses matched both USD endpoints (H05, H07 and H09). All three failed validation. [Duke Energy 10-Q](https://www.sec.gov/Archives/edgar/data/1326160/000132616024000181/duk-20240930.htm) · [Ingles Markets 10-Q](https://www.sec.gov/Archives/edgar/data/50493/000005049325000005/imkt-20241228x10q.htm) · [SmartStop 10-K](https://www.sec.gov/Archives/edgar/data/1585389/000095017025037896/ck0001585389-20241231.htm)
- **H06 and H08 · Wrong attributions were proposed and rejected.** The model tried to extract a CSX relief donation and a Tampa Electric restoration estimate actually attributed to Hurricane Milton. Neither response passed the literal-span check. H10 demonstrates a case where invalid financial content can still pass that check. [CSX proxy](https://www.sec.gov/Archives/edgar/data/277948/000027794825000017/csx-20250325.htm) · [Emera exhibit](https://www.sec.gov/Archives/edgar/data/1127248/000119312524255044/d891510dex991.htm)

In this sample neither system reliably produced complete impact records. A follow-up would require original source spans for the storm, metric, unit and each endpoint, with header context preserved when needed. A second reviewer could label a fresh set of firms and storms before any rerun. Document retrieval should be tested separately on complete filings, including how long it takes to capture a disclosure after publication. This pilot used selected snippets and one small model. Its results cannot estimate wider performance or monitoring latency.

## Reproduce the scores

Use Python 3.10 or later from this directory. The supplied predictions include the raw model replies, so scoring does not require the model.

    python pilot.py score reference.json rules_predictions.json rules_score_reproduced.json
    python pilot.py score reference.json model_predictions.json model_score_reproduced.json

For a fresh run, point the model command to a local llama.cpp server configured as in the protocol. These commands produce fresh files.

    python pilot.py run rules source-pack.json rules_predictions_new.json
    python pilot.py run model source-pack.json model_predictions_new.json --endpoint http://127.0.0.1:18794

The source pack uses EDGAR acceptance timestamps with an explicit UTC offset and preserves the formal filing date separately. Line breaks can mark skipped text. In the archived H04 note, the ordinary revenue comparison is year over year, as stated in the filing table. [CSX 10-Q](https://www.sec.gov/Archives/edgar/data/277948/000027794824000054/csx-20240930.htm)

