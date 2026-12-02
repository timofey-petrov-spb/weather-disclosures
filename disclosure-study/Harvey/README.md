# Second transfer test

After refining the accounting and operating rules on Irma, the second contextual extractor was fixed before scoring the Harvey passages. One reader chose nine passages from nine non-insurance issuers’ SEC documents. Selection was purposive. The excerpts included repairs, operating interruptions, insurance proceeds, a pooled sales estimate, upper bounds on deferred revenue and margin, and an unrelated balance sheet disclosure. References and inputs were recorded independently of predictions. Editorial gaps are marked in the inputs. [SEC documents and excerpts](source-pack.json) · [Reference judgments](reference.json)

The frozen method returned two completely correct automatic records from six impact targets. All three monetary targets had the correct number, but one had the wrong economic role. The three no-extraction controls were handled correctly. [Version 2 results](score.json)

Magellan estimated a $20 million adverse impact on distributable cash flow after allowing for expected insurance reimbursements. The method labelled the amount as insurance recovery. It also missed three examples of disrupted operations. The older evidence-checked language model got three of six impact targets correct and emitted no wrong record on this same sample. [Magellan 10-Q](https://www.sec.gov/Archives/edgar/data/1126975/000112697517000131/mmp-201793010q.htm) · [Language model comparison](previous_method.json)

Harvey was subsequently used to develop the third version. Its replay is reported separately from the external two-storm test. [Version 3 protocol](../context_v3_protocol.json)
