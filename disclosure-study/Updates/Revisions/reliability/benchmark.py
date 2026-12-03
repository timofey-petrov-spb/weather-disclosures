"""Time frozen comparators on preloaded excerpts. Benchmark rounds never read reference labels."""
import argparse
import gc
import hashlib
import json
import math
import platform
import statistics
import time

from audit import HERE, METHODS, PANELS, REVISIONS, load, verify_inputs


ROUNDS = 24
WARMUP_PASSES = 4
TARGET_NS = 20_000_000


def passes(method, pairs, count):
    for _ in range(count):
        for pair in pairs:
            method(pair)


def measure(method, pairs, count):
    cpu_start = time.process_time_ns()
    start = time.perf_counter_ns()
    passes(method, pairs, count)
    elapsed = time.perf_counter_ns() - start
    return elapsed, time.process_time_ns() - cpu_start


def pass_count(pairs):
    # One shared batch size for both versions gives the faster one ~20 ms of work.
    trial_count = 8
    fastest = min(measure(method, pairs, trial_count)[0] for method in METHODS.values())
    return max(1, math.ceil(TARGET_NS * trial_count / max(1, fastest)))


def summarize(series, count):
    wall = sorted(sample[0] / (count * 1_000_000) for sample in series)
    cpu = sum(sample[1] for sample in series) / (count * len(series) * 1_000_000)
    return {"wall_p50_ms_per_panel": round(statistics.median(wall), 6),
            "wall_p95_ms_per_panel": round(wall[math.ceil(0.95 * len(wall)) - 1], 6),
            "process_cpu_mean_ms_per_panel": round(cpu, 6)}


def checksums():
    files = [REVISIONS / "method.py", REVISIONS / "scoped/method_v2.py", HERE / "benchmark.py",
             *(p / "source-pack.json" for p in PANELS.values())]
    return {f.relative_to(REVISIONS).as_posix(): hashlib.sha256(f.read_bytes()).hexdigest() for f in files}


def benchmark():
    inputs = {name: load(path / "source-pack.json") for name, path in PANELS.items()}
    for pairs in inputs.values():
        for method in METHODS.values():
            passes(method, pairs, WARMUP_PASSES)
    batches = {name: pass_count(pairs) for name, pairs in inputs.items()}
    samples = {name: {version: [] for version in METHODS} for name in inputs}
    names = list(inputs)
    for number in range(ROUNDS):
        offset = number % len(names)
        for panel in names[offset:] + names[:offset]:
            versions = tuple(METHODS)
            if number % 2:
                versions = tuple(reversed(versions))
            for version in versions:
                elapsed, cpu = measure(METHODS[version], inputs[panel], batches[panel])
                samples[panel][version].append([elapsed, cpu])
    return {
        "environment": {"os": platform.system(), "os_release": platform.release(),
                        "architecture": platform.machine(), "processor": platform.processor(),
                        "python": platform.python_implementation() + " " + platform.python_version(),
                        "gc_enabled": gc.isenabled(), "perf_counter": time.get_clock_info("perf_counter").implementation,
                        "process_time": time.get_clock_info("process_time").implementation},
        "rounds": ROUNDS, "warmup_passes": WARMUP_PASSES, "target_batch_ns": TARGET_NS, "sha256": checksums(),
        "raw_sample_fields": ["elapsed_ns_per_batch", "process_cpu_ns_per_batch"],
        "panels": {name: {"pairs": len(inputs[name]), "passes_per_batch": batches[name],
                          "methods": {v: {"summary": summarize(records, batches[name]), "samples": records}
                                      for v, records in samples[name].items()}} for name in names}
    }


def check(record):
    if (record["sha256"] != checksums() or record["rounds"] != ROUNDS or
            record["warmup_passes"] != WARMUP_PASSES or record["target_batch_ns"] != TARGET_NS):
        raise ValueError("Archived benchmark inputs or protocol differ")
    if set(record["panels"]) != PANELS.keys():
        raise ValueError("Archived benchmark panels differ")
    for name, panel in record["panels"].items():
        if (panel["pairs"] != len(load(PANELS[name] / "source-pack.json")) or
                panel["passes_per_batch"] <= 0 or set(panel["methods"]) != METHODS.keys()):
            raise ValueError(f"Incorrect work size in {name}")
        for version, batch in panel["methods"].items():
            series = batch["samples"]
            if len(series) != ROUNDS or any(wall <= 0 or cpu < 0 for wall, cpu in series):
                raise ValueError(f"Invalid measurement in {name} / {version}")
            if batch["summary"] != summarize(series, panel["passes_per_batch"]):
                raise ValueError(f"Archived timing statistics do not recompute in {name} / {version}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check-archive", action="store_true", help="Validate the archived samples without timing again")
    args = parser.parse_args()
    verify_inputs()
    if args.check_archive:
        check(load(HERE / "timing.json"))
        print("Archived benchmark inputs, batch sizes and timing summaries verified.")
    else:
        record = benchmark()
        check(record)
        print(json.dumps(record, indent=2))
