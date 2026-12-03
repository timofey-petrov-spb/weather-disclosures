"""Recompute the archived study outputs offline with Python's standard library."""

import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory


def load(path):
    return json.loads(path.read_bytes())


def run(script, *args):
    command = [sys.executable, "-B", str(script), *(str(arg) for arg in args)]
    return subprocess.run(command, cwd=script.parent, check=True, capture_output=True, encoding="utf-8").stdout


def compare(actual, archived):
    expected = load(archived)
    if actual != expected:
        raise ValueError(f"Recomputed JSON differs from {archived}")
    return actual


def verify_hashes(root):
    expected = {}

    def add(folder, files):
        for name, digest in files.items():
            path = (folder / name).resolve()
            if expected.setdefault(path, digest) != digest:
                raise ValueError(f"Conflicting frozen digests for {path}")

    add(root, {"pilot.py": load(root / "protocol.json")["method_sha256"]})
    guard = load(root / "evidence_protocol.json")
    add(root, {"verify_evidence.py": guard["method_sha256"]})
    add(root / "Beryl", guard["input_sha256"])
    for suffix in ("", "_v2", "_v3"):
        state = load(root / f"context{suffix}_protocol.json")
        add(root, {f"extract_context{suffix}.py": state["method_sha256"], **state["dependencies"]})
        for entry in state["development_replays"].values():
            if "source" in entry:
                add(root, {entry["source"]: entry["source_sha256"], entry["reference"]: entry["reference_sha256"]})
        if "harvey_source" in state:
            add(root, {state["harvey_source"]: state["harvey_source_sha256"],
                       state["harvey_reference"]: state["harvey_reference_sha256"]})
    manifests = ("Attribution/protocol.json", "Attribution/holdout/freeze.json",
                 "Direct_Evidence/protocol.json", "Direct_Evidence/holdout/freeze.json")
    for relative in manifests:
        path = root / relative
        if path.is_file() or relative.startswith("Attribution/"):
            add(path.parent, load(path)["sha256"])
    for path, digest in expected.items():
        if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError(f"Frozen SHA-256 mismatch for {path}")
    print(f"Frozen files: verified {len(expected)} unique SHA-256 digests.")


def external_panel(root, scratch):
    external = root / "External"
    scratch.mkdir()
    for name in ("compare_methods.py", "source-pack.json", "reference.json", "model_predictions.json"):
        shutil.copyfile(external / name, scratch / name)
    source, reference = (scratch / name for name in ("source-pack.json", "reference.json"))
    checked = scratch / "model_guard.json"
    run(root / "verify_evidence.py", source, scratch / "model_predictions.json", reference, checked)
    compare(load(checked), external / checked.name)
    for version in ("v2", "v3"):
        predictions = scratch / f"{version}_predictions.json"
        scores = scratch / f"{version}_score.json"
        run(root / f"extract_context_{version}.py", source, predictions)
        compare(load(predictions), external / predictions.name)
        run(root / "pilot.py", "score", reference, predictions, scores)
        compare(load(scores), external / scores.name)
    results = compare(json.loads(run(scratch / "compare_methods.py")), external / "comparison.json")
    print("\nFlorence and Michael excerpt panel")
    labels = {"language_model_with_guard": "Recorded Qwen replies + evidence checks",
              "context_v2": "Contextual rules v2", "context_v3": "Contextual rules v3"}
    for method, counts in results.items():
        row = counts["all"]
        wrong = row["incorrect_automatic"]
        noun = "record" if wrong == 1 else "records"
        print(f"  {labels[method]}: {row['correct_automatic']}/{row['positive_targets']} exact target records; "
              f"{wrong} incorrect automatic {noun}; {row['not_emitted']} excerpts without an automatic record.")
    print("  The rules run afresh. Qwen validation and scoring start from archived replies and timings.")


def full_filings(root):
    filing = root / "Full_Filings"
    print("\nHelene filing discovery from archived per-accession hit counts")
    for forward in (False, True):
        corpus = filing / "Forward" if forward else filing
        for alias in (False, True):
            flags = ["--recorded"]
            if forward:
                flags.append("--forward")
            if alias:
                flags.append("--alias")
            result = json.loads(run(filing / "replay.py", *flags))
            input_tag = result.pop("retrieval_input")
            if input_tag != "archived per-accession hit counts":
                raise ValueError("Full-filing replay did not use recorded hit counts")
            compare(result, corpus / ("alias-score.json" if alias else "baseline-score.json"))
            counts = result["counts"]
            recall_denominator = counts["tp"] + counts["fn"]
            precision_denominator = counts["tp"] + counts["fp"]
            label = ("Later window" if forward else "Initial window") + (", name + alias" if alias else ", name only")
            print(f"  {label}: {counts['tp']}/{recall_denominator} relevant filings found in {len(result['filings'])}; "
                  f"{counts['tp']}/{precision_denominator} alerts relevant.")
    print("  The replays start from archived hits after the full-text search. The initial alias was exploratory. "
          "Timing comes from recorded EDGAR acceptance, with collection delay outside this test.")


def attribution(root, scratch):
    directory = root / "Attribution"
    holdout = directory / "holdout"
    predictions = scratch / "attribution-predictions.json"
    output = scratch / "attribution-score.json"
    run(directory / "check.py", holdout / "source-pack.json", predictions)
    compare(load(predictions), holdout / "predictions.json")
    run(directory / "score.py", "holdout", holdout / "source-pack.json", holdout / "reference.json", predictions, output)
    counts = compare(load(output), holdout / "score.json")["counts"]
    print("\nIndependent joint-cause proposal screen")
    print(f"  Flagged {counts['unsupported_flagged']}/{counts['unsupported']} unsupported and "
          f"{counts['supported_flagged']}/{counts['supported']} supported proposals; local amount and storm anchor "
          f"matched in {counts['local_anchor_and_amount_matched']}/{counts['cases']} cases.")
    print("  Unflagged proposals have no detected objection from this check. They still require positive evidence.")


def direct_evidence(root):
    directory = root / "Direct_Evidence"
    script = directory / "compare.py"
    holdout = directory / "holdout"
    archived = holdout / "results.json"
    if script.is_file() and archived.is_file():
        results = compare(json.loads(run(script, holdout)), archived)
        policy = results["methods"]["direct_quote"]
        print("\nIndependent direct-quote comparison")
        print(f"  Advanced {policy['supported_advanced']} supported and {policy['unsupported_advanced']} unsupported proposals; "
              f"{policy['review_queue']}/{results['case_count']} sent to review.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--study-dir", type=Path, default=Path(__file__).resolve().parent,
                        help="Read study files from a different checkout")
    args = parser.parse_args()
    root = args.study_dir.resolve()
    verify_hashes(root)
    with TemporaryDirectory(prefix="disclosure-study-") as temporary:
        scratch = Path(temporary)
        external_panel(root, scratch / "external")
        full_filings(root)
        attribution(root, scratch)
        direct_evidence(root)
        if (root / "Updates" / "audit.py").is_file():
            updates = root / "Updates"
            score = compare(json.loads(run(updates / "audit.py")), updates / "score.json")
            releases = compare(json.loads(run(updates / "early_hits.py")), updates / "release-score.json")
            with_exhibits = sum(row["primary_and_exhibits"]["hit_filings"] for row in releases)
            primary_only = sum(row["primary_only"]["hit_filings"] for row in releases)
            routes = json.loads(run(updates / "Early" / "coverage.py", "--check"))["policies"]
            stop, exhibits = routes["stop_on_primary_hit"], routes["exhibits_first"]
            print(f"Early 8-K routing: {stop['filings_flagged']} primary-first and {exhibits['filings_flagged']} exhibits-first alerts. "
                  f"Stopping on a primary hit reached {stop['filings_with_selected_evidence_read']} evidence documents; "
                  f"reading exhibits first reached {exhibits['filings_with_selected_evidence_read']}.")
            print(f"\nIan archived replay: {score['true_leads']}/{score['relevant']} relevant periodic filings; "
                  f"{score['within_named_block']}/{score['observations']} selected proofs in named blocks. "
                  f"Early 8-K leads: {primary_only} primary-only, {with_exhibits} including exhibits.")
            revision_dir = updates / "Revisions"
            for name in ("development", "holdout"):
                panel = revision_dir / name
                result = json.loads(run(revision_dir / "score.py", panel, "--check"))
                comparable = result["reference_counts"].get("revised", 0) + result["reference_counts"].get("repeated", 0)
                print(f"Ian {name} passage pairs: {result['exact_assertions']}/{comparable} comparable pairs exact, "
                      f"{result['wrong_assertions']} incorrect comparisons.")
            scoped = revision_dir / "scoped"
            if (scoped / "evaluate.py").is_file():
                updated = json.loads(run(scoped / "evaluate.py", "--check"))
                new = updated["prospective_helene_milton"]["scoped_v2"]
                print(f"Helene/Milton prospective pairs: {new['exact_assertions']} exact, "
                      f"{new['withheld_comparable']} comparable revisions sent to review, "
                      f"{new['wrong_assertions']} incorrect automatic comparisons.")
            reliability = revision_dir / "reliability"
            stability = json.loads(run(reliability / "audit.py", "--check"))
            run(reliability / "benchmark.py", "--check-archive")
            print(f"Helene/Milton pairs left for review by v2: "
                  f"{stability['prospective_helene_milton']['counts']['v2']['queue']}.")
            tables = revision_dir / "table_scope"
            run(tables / "replay.py", "--check")
            laura = json.loads(run(tables / "transfer.py", "--check"))["guarded_table"]["counts"]
            print(f"Laura selected cells: {laura['exact']} exact, {laura['missed']} supported changes "
                  f"withheld and {laura['withheld_noncomparable']} unsupported comparisons withheld.")
            for name in ("development", "new_insurers"):
                replayed = json.loads(run(tables / "full_reports" / "evaluate.py", name, "--check"))
                counts = replayed["counts"]
                print(f"Archived full-filing decisions ({name}): {counts['exact']} exact, "
                      f"{counts['wrong']} wrong, {counts['missed']} supported changes withheld. "
                      f"Review queue: {replayed['review_queue']}/{replayed['pairs']}.")
            stacked = tables / "full_reports" / "stacked"
            if stacked.is_dir():
                for relative, digest in load(stacked / "archive-hashes.json").items():
                    if hashlib.sha256((stacked / relative).read_bytes()).hexdigest() != digest:
                        raise ValueError(f"Different archived study file: {relative}")
                for panel in ("laura", "reopened", "unseen"):
                    compared = json.loads(run(stacked / "evaluate_panels.py", panel, "--check"))
                    policy = compared["hierarchical"]
                    print(f"Hierarchical reader ({panel}): {policy['counts']['exact']} exact, "
                          f"{policy['counts']['wrong']} wrong, {policy['counts']['missed']} missed, "
                          f"{policy['review_queue']}/{policy['pairs']} in review.")
                watch = stacked / "watchlist"
                run(watch / "as_of.py", "--check")
                run(watch / "as_of.py", "--as-of", "2009-02-27T19:10:09Z", "--check")
                dated = compare(json.loads(run(watch / "score.py")), watch / "score.json")
                print(f"Ike dated watchlist: {dated['filings']} filings, {dated['counts']['exact']} exact, "
                      f"{dated['counts']['correctly_withheld']} incomparable pairs withheld.")
                access = json.loads(run(stacked / "review/evaluate_access.py", "--check"))
                ranked = access["metrics"]["ranked"]
                print(f"Ranked evidence access: {ranked['hits_at_3']}/{access['filings']} marked "
                      f"amounts visible in up to three passages per filing.")
                mixed = stacked / "mixed"
                if mixed.is_dir():
                    for relative, digest in load(mixed / "archive-hashes.json").items():
                        if hashlib.sha256((mixed / relative).read_bytes()).hexdigest() != digest:
                            raise ValueError(f"Different mixed-channel study file: {relative}")
                    for panel in ("laura", "reopened", "ipc_odyssey", "transfer"):
                        policies = json.loads(run(mixed / "experiment.py", panel, "--check"))
                        scores = policies["combined"]
                        print(f"Text and grouped dollar columns ({panel}): {scores['counts']['exact']} exact, "
                              f"{scores['counts']['wrong']} wrong, {scores['counts']['missed']} missed, "
                              f"{scores['review_queue']}/{scores['pairs']} in review.")
                    event_scope = mixed / "scoped_events"
                    if event_scope.is_dir():
                        for rel, digest in load(event_scope / "archive-hashes.json").items():
                            if hashlib.sha256((event_scope / rel).read_bytes()).hexdigest() != digest:
                                raise ValueError(f"Different event-period experiment file: {rel}")
                        for panel in ("laura", "reopened", "ipc_odyssey", "blue_james", "new_issuers"):
                            scores = json.loads(run(event_scope / "run.py", panel, "--check"))["new"]
                            c = scores["counts"]
                            print(f"Event-period reader ({panel}): {c['exact']} exact, {c['wrong']} wrong, "
                                  f"{c['missed']} missed, {scores['review_queue']}/{scores['pairs']} in review.")
                        run(event_scope / "audit_readers.py", "--check")
                        run(event_scope / "audit_readers.py", "--access", "--check")
                        measures = json.loads(run(event_scope / "audit_measure.py", "--check"))["summary"]
                        print(f"Separate packet reading: {measures['numerical_matches']}/{measures['eligible_pairs']} "
                              f"matched the numbers; {measures['full_measure_matches']}/{measures['eligible_pairs']} "
                              f"also matched the financial measure, and {measures['controls_correctly_withheld']}/"
                              f"{measures['controls']} pooled pairs were withheld.")
                        audit = event_scope / "loss_measure" / "replay.py"
                        if audit.is_file():
                            final = json.loads(run(audit, "--check"))
                            for panel in ("historical", "modern"):
                                choice = "with_cutoff" if panel == "modern" else "combined"
                                c = final[panel][choice]["counts"]
                                print(f"Frozen financial-definition reader ({panel}): {c['full_matches']}/{c['supported']} "
                                      f"strict matches; {c['wrong_releases']} incorrect releases; "
                                      f"{c['controls_withheld']}/{c['controls']} noncomparable controls withheld.")
    print("\nReproduced the archived results without writing to the study directory.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, subprocess.CalledProcessError) as error:
        sys.exit(f"Reproduction failed: {error}\n{getattr(error, 'stderr', '') or ''}")
