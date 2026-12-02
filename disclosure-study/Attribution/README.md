# Monetary attribution check

Pyxus linked a $63.5 million revenue decline to Hurricane Florence and foreign tariffs. The contextual rules assigned the whole decline to the storm. This follow-up checks a proposed dollar figure for explicit joint causes, and retains separately quantified storm amounts. [Pyxus filing](https://www.sec.gov/Archives/edgar/data/939930/000093993019000025/pyx-20181231.htm) · [Frozen method](protocol.json)

## Independent result

The check flagged **0 of 5 unsupported amounts** and **0 of 4 supported amounts** on nine new proposals from SEC filings about Sandy, Ida and Ian. It found a local storm anchor and the printed amount in eight excerpts. The remaining excerpt used the spelling “Super Storm Sandy,” outside the check's pattern. The cases and labels were frozen separately, with one source reviewer. An unflagged result indicates the absence of a local objection only. [Selection](holdout/source-selection.md) · [Case-level results](holdout/score.json) · [Input hashes](holdout/freeze.json)

| Miss | Why the proposed amount needed review |
|---|---|
| C01 · FirstEnergy | The $230 million change in deferrals covered Sandy and a derecho. The check did not recognize the derecho as a separate cause. [Filing](https://www.sec.gov/Archives/edgar/data/1407703/000103129613000010/fe-12312012x10k.htm) |
| C03 · Phillips 66 | The $1.298 billion impairment reflected storm damage and a strategic reassessment. The latter was outside the cause vocabulary, and the amount appeared after a gap. [Filing](https://www.sec.gov/Archives/edgar/data/1534701/000153470121000209/psx-20210930.htm) |
| C05 · Sun Communities | The $18.7 million was an aggregate cash-flow movement. Ian insurance receivables were one item among working-capital changes. The check did not connect the qualifier to the aggregate. [Filing](https://www.sec.gov/Archives/edgar/data/912593/000091259323000080/sui-20221231.htm) |
| C08 · Allegiant | The $52.1 million impairment covered Ian, another weather incident and a fire. The cause list and amount appeared in separate fragments. [Filing](https://www.sec.gov/Archives/edgar/data/1362468/000136246823000014/algt-20221231.htm) |
| C09 · Fairway | The $114.7 million was the full-period sales increase. New stores explained most of it; the Sandy closure affected another comparison. Recovering the composition required broader context. [Filing](https://www.sec.gov/Archives/edgar/data/1555492/000155837014000048/fwm-20140330x10k.htm) |

## Known-case replay

A [second independent panel](../Direct_Evidence/README.md) compares this objection check with mandatory direct evidence on the same supplied amounts.

On the earlier Florence and Michael panel, the added check removed the single incorrect V3 extraction, Pyxus, and left V3 with zero automatic records. The existing evidence-checked Qwen method retained its three exact automatic records. Across Helene, Beryl, Irma, Harvey and this earlier panel, the check preserved all 25 exact V3 records and all 12 exact records accepted by the existing Qwen evidence check. These replays show the change on known examples. The independent panel showed no reduction in attribution errors. [Replay data](replay.json) · [Earlier panel](../External/comparison.json)

## Reproduce

Run from this directory with Python 3.10 or later. Proposals and prior model outputs are included.

```text
python -m unittest -v test_check
python check.py holdout/source-pack.json holdout/predictions.json
python score.py holdout holdout/source-pack.json holdout/reference.json holdout/predictions.json holdout/score.json
python score.py replay replay.json
```
