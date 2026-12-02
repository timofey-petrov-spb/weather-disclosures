# Verify the original SEC sources

`verify_sources.py` checks the five scoped pairs against ten archived original EDGAR HTML documents. Install `lxml` for this optional check. The offline comparison and score commands do not require it.

```sh
python -m pip install lxml
python verify_sources.py --archive path/to/downloaded-html
```

Run with `source-pack.json` and `source-proof.json` beside the script or pass their paths using `--input` and `--proof`. Download each HTML document from the `document.url` in `source-proof.json` without altering its bytes. Name the files by their original filename, SEC accession plus `.htm`, or the short proof key plus `.htm`. The archive is opened read-only. A later EDGAR representation may contain equivalent financial text and still differ from the frozen HTML hash.

The verifier checks SHA-256, UTC acceptance metadata consistency, exact normalized spans, and the alignment of the selected amount with its local scope, header, period and currency. It does not read the labels or change the experiment. See [the provenance correction](provenance-correction.md) for the RNRK table scale locator.
