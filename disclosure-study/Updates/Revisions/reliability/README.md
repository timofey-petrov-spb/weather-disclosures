# How much can an analyst trust the apparent gain?

On seven previously examined Hurricane Ian pairs, the first comparator supported one numerical comparison and the second supported two. All of the gain comes from Hagerty’s repeated $10m estimate. Remove Hagerty and both versions recover one of the two remaining comparable pairs. The new version still misses Markel’s genuine revision. [Case-by-case audit and issuer omissions](audit.json) · [Ian passages and SEC links](../holdout/source-pack.json)

## What goes to an analyst?

The unit of work is one pair of dated, preselected filing excerpts. A pair can support a revision, a repeated estimate, or a request for human review. An exact release has the correct status, gross/net basis, both dollar amounts and the signed change. The replay verifies the quoted evidence of each numerical output.

| Panel | Supported comparisons in reference | Exact releases, v1 / v2 | Incorrect releases, v1 / v2 | Review queue, v1 / v2 | Queue if every pair is reviewed |
|---|---:|---:|---:|---:|---:|
| Two Ian development examples | 2 | 2 / 2 | 0 / 0 | 0 / 0 | 2 |
| Seven earlier Ian pairs, known during v2 development | 3 | 1 / 2 | 0 / 0 | 6 / 5 | 7 |
| Five Helene and Milton pairs, evaluated after the v2 freeze | 3 | 0 / 0 | 0 / 0 | 5 / 5 | 5 |

On the five-pair panel all three comparable cases are Helene revisions. The two Milton cases are both controls. Omitting Helene leaves no positive to score. Omitting Milton leaves three missed revisions. Both methods have the same review workload as a queue-everything policy on this panel. These counts describe the queue under that policy. Analyst minutes and the cost of a mistaken release were not measured. [Fresh passages and SEC links](../scoped/holdout/source-pack.json) · [Reference judgments](../scoped/holdout/reference.json)

## Stability of the estimate

The audit reruns both frozen methods in forward, reverse and ten hash-ordered sequences, discarding duplicate orders. On the three panels this yielded 2, 12 and 11 distinct sequences. For every case, the complete returned record matched across all its orders, including amounts, reasons and evidence offsets. These deterministic methods have no training or sampling step. Sequence stability measures repeatability. Omitting an issuer tests how much the result depends on the selected cases.

The archive retains each reference decision, paired gains and losses, exact counts and queue sizes after omitting each issuer or storm. Omission groups that would leave no observations are skipped. The three panels remain separate because their development histories differ. The cases were selected deliberately, so these results do not give a population confidence interval or an error rate for a new storm. [Replayed decisions](audit.json) · [Original selection protocol](../scoped/holdout/selection.md)

## What does the additional comparison cost?

Times are milliseconds for one pass over **the whole named panel** on a single Windows 11 / AMD64 machine with CPython 3.14.6. Each observation is a batch-average time per panel. The p95 is the nearest-rank 95th percentile of those batch averages.

| Fixed excerpt panel | v1 wall p50 / p95, ms | v2 wall p50 / p95, ms | v1 / v2 mean process CPU, ms |
|---|---:|---:|---:|
| Two Ian development pairs | 0.204 / 0.217 | 0.404 / 0.440 | 0.211 / 0.431 |
| Seven earlier Ian pairs | 0.504 / 0.557 | 1.127 / 1.234 | 0.452 / 1.157 |
| Five Helene and Milton pairs | 0.142 / 0.151 | 0.277 / 0.294 | 0.134 / 0.282 |

The inputs were already in memory. Each method received four warm-up passes. Both versions then processed identical cases in 24 paired rounds, alternating which version ran first and rotating the order of the panels. The two versions used the same batch size within each panel. Repeated passes give hardware timers time to accumulate measurable work. The archive includes every raw elapsed and process-CPU observation. Timings cover just the comparison routine and exclude network, filing parsing, verification, analyst work and cold start. Single-request tail latency and end-to-end speed need their own measurements. [Timing samples, environment and batch sizes](timing.json)

On the latest panel the extra processing produced no additional releases. To change the workload, the system needs to recover the correct row and column behind the RenaissanceRe and Cincinnati amounts and verify their accounting units. The HCI pair also needs context from the surrounding prose. The five examples are now available for regression testing. Testing on new filings will show whether a change transfers. [Five cases with source locations](../scoped/README.md)

## Reproduce

Run these commands from the repository root with Python 3.10 or later. The first replays the quality audit, the second checks that the archived timing summaries match the raw samples, and the third produces new measurements on the current machine. All three check the frozen inputs.

```sh
python disclosure-study/Updates/Revisions/reliability/audit.py --check
python disclosure-study/Updates/Revisions/reliability/benchmark.py --check-archive
python disclosure-study/Updates/Revisions/reliability/benchmark.py
```
