# Hurricane Helene — full-filing retrieval replay

A name-only search found **4 of 6 relevant filings** in an exhaustive set of **8 periodic reports** from four electric utilities. All four alerts were relevant. The two misses both came from PPL Corporation, whose reports described Helene as the **Kentucky September 2024 Storm**. A dated alias derived from a Kentucky Public Service Commission application recovered both misses on this same set. Its inclusion was prompted by these errors, so the improvement is exploratory.

## Scope and evidence

The replay starts at the time of the [NHC landfall update](https://www.nhc.noaa.gov/archive/2024/al09/al092024.update.09270318.shtml) on September 27, 2024 at 03:20 UTC and includes SEC acceptances through March 31, 2025 Eastern time. The watchlist is a purposive panel of four electric utility parents with operations in potentially exposed areas, each absent from the earlier excerpt pilots. Georgia Power, Dominion Energy South Carolina, Appalachian Power and LG&E / KU account for their territorial coverage. Within that watchlist, the corpus includes **every** 10-Q or 10-K in the parent CIKs' submissions feeds whose acceptance was inside the window. Inclusion does not depend on whether a document mentions a storm. Each accession is counted once even when the primary filing includes multiple registrants. Exhibits, stand-alone subsidiary submissions, 8-Ks, prospectuses and press releases are outside the corpus. [Selection protocol](protocol.json) · [SEC submissions documentation](https://www.sec.gov/search-filings/edgar-application-programming-interfaces)

The baseline searches each complete primary filing's visible HTML text for the word *Helene*. A separate manual read of named and broader weather, storm damage and restoration passages assessed whether the filing disclosed an effect on an issuer's own operations or finances. The broader read surfaced descriptions without the event name. A single reviewer adjudicated these, with a matching dated state regulator source required for an unnamed description. [Manual labels and source anchors](manual-reference.json)

| Filing and report period | Findings in scope | Query hit | Alias overlay |
|---|---|---:|---:|
| [Southern 10-Q · Sep 2024](https://www.sec.gov/Archives/edgar/data/92122/000009212224000089/so-20240930.htm) | Georgia Power reported approximately $1.1bn of estimated incremental restoration costs | Yes | Yes |
| [Dominion 10-Q · Sep 2024](https://www.sec.gov/Archives/edgar/data/715957/000095017024119871/d-20240930.htm) | No attributable impact found in the eligible filing | No | No |
| [PPL 10-Q · Sep 2024](https://www.sec.gov/Archives/edgar/data/922224/000092222424000030/ppl-20240930.htm) | LG&E / KU asset damage and $12m of estimated storm costs through September 30 | **Miss** | Yes |
| [AEP 10-Q · Sep 2024](https://www.sec.gov/Archives/edgar/data/4904/000000490424000100/aep-20240930.htm) | About 260,000 outages and $140m of estimated restoration costs at Appalachian Power | Yes | Yes |
| [AEP 10-K · Dec 2024](https://www.sec.gov/Archives/edgar/data/4904/000000490425000027/aep-20241231.htm) | Repeats outage count and reports approximately $98m of incremental O&M expenses incurred and deferred, a component with narrower scope than the earlier estimate | Yes | Yes |
| [PPL 10-K · Dec 2024](https://www.sec.gov/Archives/edgar/data/922224/000092222425000009/ppl-20241231.htm) | Describes the same storm damage and the December 4 approval of regulatory asset accounting | **Miss** | Yes |
| [Southern 10-K · Dec 2024](https://www.sec.gov/Archives/edgar/data/92122/000009212225000018/so-20241231.htm) | Reports approximately $870m of incremental restoration costs, including $750m deferred to the storm-damage regulatory asset | Yes | Yes |
| [Dominion 10-K · Dec 2024](https://www.sec.gov/Archives/edgar/data/715957/000095017025028387/d-20241231.htm) | No attributable impact found in the eligible filing | No | No |

## Discovery results and reporting time

| Method | TP / FP / FN / TN | Precision | Recall |
|---|---|---|---|
| Frozen name-only baseline | 4 / 0 / 2 / 2 | 4/4 | 4/6 |
| Post hoc name plus docket-backed alias | 6 / 0 / 0 / 2 | 6/6 | 6/6 |

Both PPL filings point to an October 15, 2024 Kentucky commission filing from LG&E and KU. The [case record](https://psc.ky.gov/Case/ViewCaseFilings/2024-00329) dates the submission and the [application](https://psc.ky.gov/pscecf/2024-00329/rick.lovekamp%40lge-ku.com/10152024032933/02-LGE_KU_Application_2024-00329.pdf#page=4) names Helene. The exact publication time is unverified. The overlay uses October 16 at 04:00 UTC, the start of the next Eastern date, as an availability proxy. It requires the PPL parent CIK, a matching storm heading and references to LG&E and KU, October 15, and the KPSC near the heading. The application is corroboration and is never counted as a SEC lead. [Alias and availability metadata](event-alias.json)

| Parent | Earliest relevant SEC acceptance in scope (UTC) | Time since NHC update | First lead by baseline / alias |
|---|---|---|---|
| Southern | [2024-10-30 22:17:34](https://www.sec.gov/Archives/edgar/data/92122/000009212224000089/0000092122-24-000089-index.htm) | 33 days, 19 hours | Oct 30 / Oct 30 |
| PPL | [2024-11-01 16:34:38](https://www.sec.gov/Archives/edgar/data/922224/000092222424000030/0000922224-24-000030-index.htm) | 35 days, 13 hours | None / Nov 1 |
| AEP | [2024-11-06 12:05:51](https://www.sec.gov/Archives/edgar/data/4904/000000490424000100/0000004904-24-000100-index.htm) | 40 days, 9 hours | Nov 6 / Nov 6 |
| Dominion | No qualifying 10-Q/K found | — | None / none |

Acceptance is the clock for this simulated replay. Southern's October 30 evening acceptance corresponds to an October 31 formal filing date. The time since the advisory measures when the eligible report entered the replay, with no estimate of real-time collection lag. The gaps cannot establish absence of earlier company disclosures. For example, a separate [Dominion Energy South Carolina state filing](https://dms.psc.sc.gov/Attachments/Matter/248ac013-14b5-46ae-b4eb-e7b8569c9450#page=3) reports around 447,000 customers affected and $36.3m of qualifying deferral costs. This falls outside the parent SEC corpus. The four parents are a targeted sample, and repeat filings from the same group are dependent observations. The baseline evaluates document discovery. It does not evaluate monetary extraction or coverage beyond the watchlist.

## Reproduce the replay

Run inside this directory with Python 3.10 or later. To reproduce the scores offline, use the archived keyword and alias hit counts from each full filing. The accession manifest includes SEC links, UTC acceptance times and checksums. The reference labels are stored separately.

```sh
python replay.py --recorded
python replay.py --recorded --alias
python replay.py --forward --recorded --alias
```

To repeat the search on the text itself, restore the pinned originals using `curl`, `lxml` and an identifying contact. The restore verifies each normalized filing against its recorded checksum. Full-text snapshots are local cache files. After restoration the commands below work offline.

```sh
python replay.py --restore --user-agent "Organization contact@example.com"
python replay.py --forward --restore --user-agent "Organization contact@example.com"
```

```sh
python replay.py
python replay.py --alias
python replay.py --as-of 2024-11-02T00:00:00Z
python replay.py --alias --as-of 2024-11-02T00:00:00Z
python replay.py --review
```

The checked final outputs are [baseline-score.json](baseline-score.json) and [alias-score.json](alias-score.json). [filing-manifest.json](filing-manifest.json) maps every accession to both its full SEC document and index metadata. To refresh the archive from EDGAR, install `lxml`, make `curl` available and run `python replay.py --freeze --user-agent "Organization contact@example.com"` with an accurate identifying User-Agent. A refresh redownloads the primary HTML; EDGAR markup can change even when conduct and values in the filing remain the same. [SEC fair access guidance](https://www.sec.gov/search-filings/edgar-search-assistance/accessing-edgar-data)
