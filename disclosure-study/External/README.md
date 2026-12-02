# Final test on Florence and Michael

A source reviewer selected 12 short SEC excerpts from 12 documents, covering 11 non-insurance issuers and two storms. Eight contained an extractable company impact and four required review or exclusion. Each system received the same source text. The test had one source-based reference per item, a deliberately difficult case mix, and no subsequent tuning. It measures extraction from supplied passages. [Case selection](source-selection.md) · [SEC source links](source-pack.json) · [Reference](reference.json) · [Evaluation design](../external_evaluation.json)

| Method | Florence, correct / targets | Michael, correct / targets | Incorrect automatic records, both storms |
|---|---:|---:|---:|
| Local Qwen with evidence checks | 1/4 | 2/4 | 0 |
| Earlier contextual rules | 0/4 | 0/4 | 1 |
| Final contextual rules | 0/4 | 0/4 | 1 |

The evidence-checked language model returned Mediacom’s $7.9 million in network repair capital expenditure, Chesapeake Utilities’ service disruption, and a five-day mill interruption at KapStone. Those were its only automatic records. Five other target impacts still required inspection, including a hotel damage estimate with correct raw endpoints that the evidence check rejected. Raw monetary accuracy alone omits attribution, accounting role and evidence quality. [Mediacom 10-K](https://www.sec.gov/Archives/edgar/data/1161366/000119312519069171/d632067d10k.htm) · [Chesapeake 10-K](https://www.sec.gov/Archives/edgar/data/19745/000162828019002015/cpk1231201810-k.htm) · [KapStone exhibit](https://www.sec.gov/Archives/edgar/data/1325281/000110465918063499/a18-37058_1ex99d2.htm)

Both rules-based versions attributed the full $63.5 million decline in sales and other operating revenues in the North American leaf segment at Pyxus to Florence. The filing also cites foreign tariffs and gives no storm-specific allocation. In an analyst workflow this record should be held for review. A successful replay on the four familiar storms did not predict complete extraction on these new excerpts. [Pyxus 10-Q](https://www.sec.gov/Archives/edgar/data/939930/000093993019000025/pyx-20181231.htm) · [Per-item comparison](comparison.json)

## Reproduce from this directory

The [offline review exercise](review.html) lets an analyst record a decision before revealing the pilot reference. The initial queue contains the nine cases without an automatic evidence-checked model record. Five of those nine contain a target impact under the reference policy.

The recorded Qwen proposals allow offline reproduction. The evaluation counts a wrong metric on a genuine impact as an incorrect automatic record. Exact matching covers the record type, economic metric and both USD boundaries. Chronology, estimating status, company-wide scope and operational quantities are not separate scored fields. The reference was developed with research-assistant support and one source review per case. Applicant sign-off can be recorded separately in the review exercise.

    python ../verify_evidence.py source-pack.json model_predictions.json reference.json model_guard.json
    python ../extract_context_v2.py source-pack.json v2_predictions.json
    python ../extract_context_v3.py source-pack.json v3_predictions.json
    python compare_methods.py
