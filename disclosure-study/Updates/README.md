# What would an analyst have seen after Hurricane Ian?

[Download the interactive timeline (ZIP)](https://raw.githubusercontent.com/timofey-petrov-spb/weather-disclosures/main/disclosure-study/Updates/Viewer/ian-timeline.zip). Open the HTML inside. Set the date to October 12 to see Universal's first in-scope release, then to March 10 after 21:09:32 UTC to see the revised HCI estimate. [Viewer instructions](Viewer/README.md)

[Follow the estimate from one filing to the next](Revisions/README.md). HCI’s annual disclosure revised its Hurricane Ian estimate. A [separate comparison on Helene and Milton](Revisions/scoped/README.md) shows where the method still needs an analyst.

Universal Insurance Holdings put its roughly **$1 billion gross ultimate loss estimate** in a press release attached to an SEC Form 8-K. The SEC accepted the filing on October 11, 2022, almost **22 days before** the company's first post-landfall 10-Q. A system waiting for the quarterly report would have missed that earlier opportunity. [October 11 release](https://www.sec.gov/Archives/edgar/data/891166/000089116622000107/hurricaneianupdate.htm) · [November 2 quarterly report](https://www.sec.gov/Archives/edgar/data/891166/000089116622000114/uve-20220930.htm)

The replay starts with the September 28 NHC bulletin about landfall near Cayo Costa. The bulletin gave 19:05 UTC for landfall and 19:10 UTC as its own issue time. We used the latter to start monitoring two named Florida insurers. Times below are when the SEC accepted the filings. [NHC bulletin](https://www.nhc.noaa.gov/archive/2022/al09/al092022.update.09281909.shtml) · [Fixed watchlist and evaluation](design.json)

### How much earlier did current reports give a lead?

| Issuer | First eligible 8-K with evidence of a company impact (UTC) | First subsequent 10-Q (UTC) | Difference in SEC acceptance times |
|---|---|---|---:|
| Universal | [Oct 11, 21:13](https://www.sec.gov/Archives/edgar/data/891166/000089116622000107/hurricaneianupdate.htm) | Nov 2, 20:31 | 21 days, 23 h 18 min |
| HCI | [Nov 8, 21:30](https://www.sec.gov/Archives/edgar/data/1400810/000095017022023268/hci-ex99_1.htm) | Nov 9, 21:01 | 23 h 31 min |

We checked every 8-K for each company between the bulletin and its first 10-Q, including the primary document and each indexed EX-99 release. The same event-name search matched just **one of the three primaries**. With the releases included, it flagged **all three filings**. Universal's October 11 primary already mentioned Ian; its exhibit supplied the estimate. HCI's release reported an effect on reinsurance-contract benefits, a different measure from the gross loss estimate in its quarterly report. Other communication channels could have disclosed impacts earlier. This replay measures the reporting lead available within the chosen SEC forms. [8-K source audit](Early/README.md) · [Document-level search results](release-hits.json)

### What changed in the six periodic filings?

We included every original 10-Q and 10-K from the two issuers through May 31, 2023. One source-checked observation per filing illustrates what an analyst could add to the record.

| SEC acceptance | Source-checked observation | How to use the figure |
|---|---|---|
| [Universal · Nov 2, 2022](https://www.sec.gov/Archives/edgar/data/891166/000089116622000114/uve-20220930.htm) | Approximately $1bn in gross ultimate loss from Ian | The October 11 release already disclosed the rounded estimate. |
| [HCI · Nov 9, 2022](https://www.sec.gov/Archives/edgar/data/1400810/000095017022023815/hci-20220930.htm) | $970m in estimated consolidated gross losses, including loss adjustment expenses | Establishes the basis for comparison with the annual note. |
| [Universal · Feb 28, 2023](https://www.sec.gov/Archives/edgar/data/891166/000089116623000022/uve-20221231.htm) | Still approximately $1bn | The rounded disclosure gives no information about smaller revisions. |
| [HCI · Mar 10, 2023](https://www.sec.gov/Archives/edgar/data/1400810/000095017023007271/hci-20221231.htm) | $847.5m estimated gross losses and adjustment expenses | A **$122.5m downward revision** from $970m. Note 14 reports in thousands of dollars. HCI gives a separate retained estimate. |
| [Universal · May 2, 2023](https://www.sec.gov/Archives/edgar/data/891166/000089116623000044/uve-20230331.htm) | $9.1m additional ceded premium earned in Q1 from reinstatement | A quarterly reinsurance premium item. Keep it separate from loss estimates. |
| [HCI · May 10, 2023](https://www.sec.gov/Archives/edgar/data/1400810/000095017023020482/hci-20230331.htm) | $57.247m reserve reduction primarily for Ian and Irma | The filing leaves the Ian-only amount unknown. |

### What the software recovered

The search surfaced **6 of 6 relevant periodic filings**. All six filings contained a relevant disclosure, so this panel cannot measure false alarms on irrelevant filings. It returned 84 event-name blocks; two repeated earlier wording. The passages for all six independently selected observations appeared directly in matched blocks, and remained reachable after collapsing those two repeats. One proof occurred twice in the same filing. [Frozen method](freeze.json) · [Case-level scores](score.json) · [Financial interpretation and short proof for each row](reference.json)

Finding the source passage still leaves work for the analyst. The comparison tagged **zero** changes in amounts under otherwise identical wording. HCI restated the estimate in a different sentence and dollar scale; its passage was marked as new text. The $122.5m revision above comes from comparing the two disclosures on a common accounting basis. The six selected observations are examples, not a census of every impact in these reports.

A [follow-up comparison of storm loss estimates](Revisions/README.md) recovered HCI's revision automatically on the six known filings. It also distinguishes performance on selected passages from retrieval in other insurers' original documents.

### Replay a date or inspect the sources

From the repository root, use Python 3.10 or later. These commands work offline on the published block indices and SEC acceptance times. The date filter is inclusive. A lower bound passed to `--since` is exclusive, and comparison with the prior filing still uses the earlier history.

```sh
python disclosure-study/Updates/tracker.py --cik 1400810 --as-of 2023-03-10T21:09:31Z
python disclosure-study/Updates/tracker.py --cik 1400810 --as-of 2023-03-10T21:09:32Z
python disclosure-study/Updates/audit.py
python disclosure-study/Updates/early_hits.py
```

For a full-text rerun, provide your own identifying SEC contact. The first command downloads the six pinned periodic reports and checks their byte-level fingerprints. The second locates each quoted proof and rechecks every match against the original. The third repeats the early search in the 8-K primaries and the releases. The final command verifies the periodic accession list against the SEC submissions feed.

```sh
python disclosure-study/Updates/tracker.py --raw-dir ian-cache --fetch --contact "Organization contact@example.com"
python disclosure-study/Updates/audit.py --raw-dir ian-cache
python disclosure-study/Updates/early_hits.py --raw-dir ian-cache --contact "Organization contact@example.com"
python disclosure-study/Updates/inventory.py --contact "Organization contact@example.com"
```

Add `--details` to a periodic replay with `--raw-dir` to see the matched text, its neighboring blocks and the corresponding earlier block where a comparison exists. [SEC fair access guidance](https://www.sec.gov/search-filings/edgar-search-assistance/accessing-edgar-data)
