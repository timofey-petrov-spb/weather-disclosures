# Does restoring a continuous paragraph change the decision?

We returned to the seven original filings after scoring their short excerpts. For each proposal, the same source-selection rule recovered the paragraph containing the target amount, plus the preceding block when it fit within 1,600 characters. All seven dollar amounts matched. Five windows included the full name of the hurricane. The other two referred back to it. [Fixed selection rule](audit-method.md) · [Coverage by filing](coverage.json) · [Short passages with links](publication-proofs.json)

The answers stayed the same in all seven cases. On the continuous text the joint-cause check still let all four unsupported proposals through. The direct-quote check still deferred all three supported proposals as well as the four unsupported ones. Here changing the input boundaries alone did not rescue either method. This paired comparison reuses the same filings, proposals, source judgments and frozen methods. [Before/after results](sensitivity-results.json)

### Rebuild from SEC originals

From the repository root, use Python 3.10+ and install `pdfplumber` for the one PDF. Supply your own identifying contact for SEC requests. Each command below assumes the same working directory. The first writes reconstructed text to the local `context-run` folder. Each recovered document and its original link are identified in the coverage file.

```sh
python disclosure-study/Direct_Evidence/Context/recover_context.py disclosure-study/Direct_Evidence/holdout/source-pack.json --output context-run --user-agent "Organization contact@example.com"
python disclosure-study/Direct_Evidence/Context/compare_context.py context-run/continuous-source-pack.json
```
