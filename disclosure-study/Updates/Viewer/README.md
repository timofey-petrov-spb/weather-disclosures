# Hurricane Ian disclosure timeline

Download [index.html](index.html) and open it locally in a browser. The opening view is October 31, 2022 at 23:59:59 UTC with the October 11 Universal Insurance Holdings exhibit selected. Change the UTC cutoff directly or step through SEC acceptances. The issuer filter also controls which acceptances the step buttons visit. Original filings and exhibits open on SEC.gov.

Each row represents one accession. The early 8-K and its earnings or press exhibit share the same acceptance time. The later periodic reports display the recorded named-event matching block count separately from the source-checked financial example. The example and its status describe one item in that source. The full timeline is embedded for offline presentation, and the interface renders each record and its evidence only once the selected cutoff reaches the SEC acceptance time.

To regenerate the standalone page from the repository data, run:

    python build.py

The build reads [periodic reference](../reference.json), [periodic retrieval](../timeline.json), [filing manifest](../manifest.json), and [early source review](../Early/source-review.json). It uses the Python standard library. The generated index.html includes its data, CSS and JavaScript. External links are optional for offline viewing.
