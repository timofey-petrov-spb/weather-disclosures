# Hurricane Ian disclosure timeline

Download [ian-timeline.zip](ian-timeline.zip), extract it and open `Hurricane-Ian.html` in a browser. The opening view is October 31, 2022 at 23:59:59 UTC with the October 11 Universal Insurance Holdings exhibit selected. Change the UTC cutoff directly or step through SEC acceptances. The issuer filter also controls which acceptances the step buttons visit. Original filings and exhibits open on SEC.gov.

Each row represents one accession. The early 8-K and its exhibit share one acceptance time. Automated retrieval reports the number of blocks that match the hurricane name in the primary form and in each exhibit. The financial example comes from source review and describes one item in the filing.

The later periodic reports also show the automated comparison of gross Hurricane Ian loss estimates between adjacent full filings by each issuer. The replay applies HCI's annual note scale and reports its 970-to-847.5 million USD revision. Universal repeats about 1 billion USD at reported precision. For the later two comparisons the replay found no comparable gross estimate. Those filings still contain other financial disclosures. The timeline and its comparisons appear as the selected cutoff reaches each document's SEC acceptance. The full dataset is embedded in the offline HTML.

To regenerate the standalone page from the repository data, run:

    python build.py

The build reads the [filing manifest](../manifest.json), [periodic reference](../reference.json), [periodic retrieval](../timeline.json), [early source review](../Early/source-review.json), [early retrieval](../release-hits.json), and [full-report comparisons](../Revisions/full-results.json) with their [unit evidence](../Revisions/development/source-pack.json). It uses the Python standard library and produces `index.html` and the download ZIP. The HTML embeds all data, CSS, and JavaScript. Opening external source links requires internet access.
