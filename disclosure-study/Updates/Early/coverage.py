"""Revisit three early 8-Ks with different document-reading budgets."""
import argparse
import json
from pathlib import Path
import sys
from urllib.parse import urlsplit


HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from tracker import EVENT, read_blocks


def choose(documents, policy):
    primary, = [d for d in documents if d["role"] == "primary"]
    exhibits = [d for d in documents if d["role"].startswith("EX-99")]
    if policy == "primary_only":
        return [primary]
    if policy == "stop_on_primary_hit" and primary["blocks"]:
        return [primary]
    if policy == "exhibits_first":
        return exhibits if any(d["blocks"] for d in exhibits) else [*exhibits, primary]
    return [primary, *exhibits]


def locate(filings, reviews, raw_dir):
    """Reconstruct the archived proof block IDs independently of routing."""
    output = {}
    for row in filings:
        review = reviews[row["accession"]]
        sources = {doc["url"]: doc for doc in [review["primary"], *review["exhibits"]]}
        if set(sources) != {doc["url"] for doc in row["documents"]}:
            raise ValueError(f"Different source inventory for {row['accession']}")
        for doc in row["documents"]:
            src = sources[doc["url"]]
            name = Path(urlsplit(doc["url"]).path).name
            directory = raw_dir / row["accession"]
            if (directory / name).stat().st_size != src["bytes"] or doc["sha256"] != src["sha256"]:
                raise ValueError(f"Source fingerprint metadata differ for {name}")
            blocks = read_blocks({"accession": Path(name).stem, "raw_html_sha256": doc["sha256"],
                                  "url": doc["url"]}, directory)
            if [i for i, block in enumerate(blocks) if EVENT.search(block)] != doc["blocks"]:
                raise ValueError(f"Search results differ for {name}")
            if src["status"] == "issuer_effect":
                positions = [i for i, block in enumerate(blocks) if src["quote"] in block]
                if not positions:
                    raise ValueError(f"Selected proof is absent from {name}")
                output[doc["url"]] = positions
    return output


def evaluate(filings, reviews, proofs):
    expected = {e["url"] for r in reviews.values() for e in [r["primary"], *r["exhibits"]]
                if e["status"] == "issuer_effect"}
    if set(proofs) != expected or {r["accession"] for r in filings} != reviews.keys():
        raise ValueError("Archived review and search inventories disagree")
    results = {}
    for policy in ("primary_only", "stop_on_primary_hit", "exhibits_first", "primary_and_exhibits"):
        cases = []
        for row in filings:
            review = reviews[row["accession"]]
            source = {doc["url"]: doc for doc in [review["primary"], *review["exhibits"]]}
            selected = choose(row["documents"], policy)
            # Routing uses role and event-name hits only. Source labels enter here for scoring.
            distances = [abs(hit - proof) for d in selected for hit in d["blocks"]
                         for proof in proofs.get(d["url"], [])]
            cases.append({"accession": row["accession"], "issuer": review["ticker"],
                          "urls_read": [d["url"] for d in selected],
                          "html_bytes": sum(source[d["url"]]["bytes"] for d in selected),
                          "flag": any(d["blocks"] for d in selected),
                          "proof_document_read": any(d["url"] in proofs for d in selected),
                          "nearest_hit_to_proof_in_same_document": min(distances, default=None)})
        results[policy] = {"html_documents": sum(len(c["urls_read"]) for c in cases),
                           "html_bytes": sum(c["html_bytes"] for c in cases),
                           "filings_flagged": sum(c["flag"] for c in cases),
                           "filings_with_selected_evidence_read": sum(c["proof_document_read"] for c in cases),
                           "filings_with_evidence_in_matching_block": sum(
                               c["nearest_hit_to_proof_in_same_document"] == 0 for c in cases),
                           "cases": cases}
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw-dir", type=Path, help="Reopen the six SEC originals in accession subdirectories")
    parser.add_argument("--check", action="store_true", help="Require agreement with the archived results")
    args = parser.parse_args()
    filings = json.loads((HERE.parent / "release-hits.json").read_bytes())
    reviews = {r["accession"]: r for r in json.loads((HERE / "source-review.json").read_bytes())["filings"]}
    archived = HERE / "coverage.json"
    proofs = locate(filings, reviews, args.raw_dir) if args.raw_dir else json.loads(archived.read_bytes())["proof_blocks"]
    result = {"proof_blocks": proofs, "policies": evaluate(filings, reviews, proofs)}
    if args.check and json.loads(archived.read_bytes()) != result:
        raise ValueError("Replayed numbers differ from the archive")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
