"""Apply the unchanged gross-loss document search to the test's complete source artifacts."""
import argparse
import json
from pathlib import Path

from full_replay import ROOT, candidates, compare_reports
from tracker import DESIGN, fingerprint, get, source_blocks


def run(folder, contact=None):
    panel = ROOT / "holdout"
    sources = json.loads((panel / "source-checks.json").read_bytes())
    catalog = {s["url"]: s for s in sources.values()}
    pairs = json.loads((panel / "source-pack.json").read_bytes())
    documents = {}
    findings = []
    for pair in pairs:
        if pair["event"].casefold() != DESIGN["event"].casefold():
            raise ValueError("This watchlist is specific to Ian")
        for side in ("before", "after"):
            src = pair[side]
            url = src["url"]
            if url in documents:
                continue
            meta = catalog[url]
            filename = meta["local_file"]
            if Path(filename).name != filename:
                raise ValueError("Cache manifest must contain simple filenames")
            path = folder / filename
            if path.exists():
                raw = path.read_bytes()
            elif contact:
                raw = get(url, contact)
            else:
                raise ValueError(f"Missing source {filename}; supply --contact to download it")
            if fingerprint(raw) != meta["sha256"]:
                raise ValueError(f"Source differs from frozen bytes: {url}")
            if not path.exists():
                from tempfile import NamedTemporaryFile
                folder.mkdir(parents=True, exist_ok=True)
                with NamedTemporaryFile(dir=folder, delete=False) as handle:
                    tmp = Path(handle.name)
                try:
                    tmp.write_bytes(raw)
                    tmp.replace(path)
                finally:
                    tmp.unlink(missing_ok=True)
            # Only the URL, issuer and timestamps enter the search, never the supplied quote or label.
            row = {k: src[k] for k in ("url", "accepted_at_utc", "accession")}
            row["issuer"] = pair["issuer"]
            documents[url] = (row, candidates(row, source_blocks(raw, url)))
        old, before = documents[pair["before"]["url"]]
        new, after = documents[pair["after"]["url"]]
        findings.append({"id": pair["id"], "before_url": old["url"], "after_url": new["url"],
                         **compare_reports(old, new, before, after)})
    return {"target": "gross issuer-level loss from Ian", "source_files": len(documents),
            "accessions": len({r["accession"] for r, _ in documents.values()}), "pairs": findings}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw-dir", type=Path, required=True, help="Cache directory with the original SEC HTML")
    parser.add_argument("--contact", help="Identifying SEC User-Agent to download missing documented sources")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    result = run(args.raw_dir, args.contact)
    if args.check and json.loads((ROOT / "holdout" / "document-results.json").read_bytes()) != result:
        raise SystemExit("Full-source replay differs from archived results")
    print(json.dumps(result, indent=2))
