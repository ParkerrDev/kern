"""Exhaustive development campaign through the public KTB1 reader and recovery API."""
import argparse
import csv
import gzip
import json
import platform
import signal
import sys
from collections import Counter
from hashlib import sha256
from itertools import combinations
from math import comb
from pathlib import Path
from statistics import median
from time import perf_counter_ns as clock
from time import process_time_ns

from forms import query, recovery, storage, table

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PLAN = HERE / "fixtures.json"
PIN = "cd2841039fc8a09d6d29a26e92180304c757063a7b35dba7377f667f8ec52398"
SOURCES = ("forms/storage.py", "forms/recovery.py", "forms/query.py", "forms/table.py",
           "bench/recovery/run.py")
COLUMNS = ("fixture", "kind", "i", "j", "result", "read_ns", "repair_ns", "query_ns")
EXPECTED = {"control": "ok", "single": "corrected", "pair": "refused"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def plan():
    require(digest(PLAN) == PIN, "changed campaign definition")
    result = json.loads(PLAN.read_bytes())
    for f in result["fixtures"]:
        bits = f["bytes"] * 8
        require(0 < bits <= 32768 and f["singles"] == bits, "single count")
        require(f["pairs"] == (comb(bits, 2) if bits <= 512 else 0), "pair count")
    for kind in ("single", "pair"):
        total = sum(f[kind + "s"] for f in result["fixtures"])
        require(result[kind + "_trials"] == total, "total count")
    return result


def baseline(f):
    data = storage.encode(table.parse(f["source"] + "q" * f.get("append_q", 0)))
    require(len(data) == f["bytes"] and sha256(data).hexdigest() == f["sha256"], f["id"])
    return data


def inventory(f, controls):
    for i in range(controls):
        yield "control", i, -1
    for i in range(f["singles"]):
        yield "single", i, -1
    if f["pairs"]:
        for i, j in combinations(range(f["singles"]), 2):
            yield "pair", i, j


def inject(data, i, j):
    changed = bytearray(data)
    changed[i // 8] ^= 1 << (i % 8)
    if j >= 0:
        changed[j // 8] ^= 1 << (j % 8)
    return bytes(changed)


def read(f, data):
    start = clock()
    try:
        value = query.evaluate_stored(f["query"], data)
    except ValueError as error:
        if str(error) != "table checksum mismatch":
            raise
        return clock() - start, "rejected"
    duration = clock() - start
    return duration, "ok" if json.loads(table.to_json(value)) == f["answer"] else "wrong"


def repair(f, data, original, bit):
    start = clock()
    try:
        recovered = recovery.recover(data, f["sha256"])
    except ValueError as error:
        if str(error) not in ("no single-bit repair in this file",
                              "table does not match the original SHA-256"):
            raise
        return clock() - start, 0, "refused"
    duration = clock() - start
    if recovered.data != original:
        return duration, 0, "wrong"
    if recovered.bit != bit:
        return duration, 0, "location"
    query_ns, status = read(f, recovered.data)
    if status == "ok" and bit is not None:
        status = "corrected"
    return duration, query_ns, status


def attempt(f, original, kind, i, j):
    clean = kind == "control"
    data = original if clean else inject(original, i, j)
    if not clean:
        mask = (1 << i) | (1 << j if j >= 0 else 0)
        if int.from_bytes(data, "little") ^ int.from_bytes(original, "little") != mask:
            return "inactive", 0, 0, 0
    bit = None if clean else i
    # Alternate order on clean pairs to expose both paths to the same load.
    if clean and i % 2:
        repair_ns, query_ns, status = repair(f, data, original, bit)
        read_ns, direct = read(f, data)
    else:
        read_ns, direct = read(f, data)
        repair_ns, query_ns, status = repair(f, data, original, bit)
    if direct != ("ok" if clean else "rejected"):
        status = "wrong" if direct == "wrong" else "unexpected_read"
    return status, read_ns, repair_ns, query_ns


def expired(*_):
    raise TimeoutError


def peak_bytes():
    # VmHWM belongs to the current executable image, excluding the launcher.
    key = next(s for s in Path("/proc/self/status").read_text().splitlines()
               if s.startswith("VmHWM:"))
    _, size, unit = key.split()
    require(unit == "kB", "unknown VmHWM unit")
    return int(size) * 1024


def run(manifest, path):
    require((sys.platform, platform.machine(), platform.python_implementation()) ==
            ("linux", "x86_64", "CPython"), "campaign requires x86-64 Linux CPython")
    signal.signal(signal.SIGALRM, expired)
    start, cpu = clock(), process_time_ns()
    with gzip.open(path, "xt", compresslevel=6, newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(COLUMNS)
        for f in manifest["fixtures"]:
            original = baseline(f)
            for case in inventory(f, manifest["control_pairs_per_fixture"]):
                signal.setitimer(signal.ITIMER_REAL, manifest["deadline_ns"] / 1e9)
                try:
                    outcome = attempt(f, original, *case)
                except TimeoutError:
                    outcome = "timeout", 0, 0, 0
                except Exception as error:  # noqa: BLE001  Retain each failed trial for review.
                    outcome = "harness_" + type(error).__name__, 0, 0, 0
                finally:
                    signal.setitimer(signal.ITIMER_REAL, 0)
                writer.writerow([f["id"], *case, *outcome])
    return {"elapsed_ns": clock() - start, "cpu_time_ns": process_time_ns() - cpu,
            "peak_resident_bytes": peak_bytes(),
            "python": platform.python_version(), "kernel": platform.release(),
            "executable_sha256": digest(Path(sys.executable))}


def spread(ns):
    ordered = sorted(ns)
    return {"min": ordered[0], "median": median(ordered),
            "p95": ordered[(95 * len(ns) - 1) // 100], "max": ordered[-1]}


def fixture_report(reader, f, controls):
    samples = {key: [] for key in ("query", "verified_query", "paired_overhead", "detect",
                                   "repair", "repair_then_query", "refuse_pair")}
    counts = Counter()
    for kind, i, j in inventory(f, controls):
        name, observed, a, b, result, direct, repair_ns, query_ns = next(reader)
        require((name, observed, int(a), int(b)) == (f["id"], kind, i, j), "inventory mismatch")
        counts[result] += 1
        require(result == EXPECTED[kind], f"{name} {kind} {i} {j} got {result}. Retain raw log.")
        read_ns, fix, after = int(direct), int(repair_ns), int(query_ns)
        require(read_ns > 0 and fix > 0 and (after == 0 if kind == "pair" else after > 0), "timing")
        if kind == "control":
            samples["query"].append(read_ns)
            samples["verified_query"].append(fix + after)
            samples["paired_overhead"].append(fix + after - read_ns)
        else:
            samples["detect"].append(read_ns)
            if kind == "single":
                samples["repair"].append(fix)
                samples["repair_then_query"].append(fix + after)
            else:
                samples["refuse_pair"].append(fix)
    return {"id": f["id"], "bytes": f["bytes"], "sha256": f["sha256"], "counts": counts,
            "ns": {k: spread(xs) for k, xs in samples.items() if xs}}


def report(manifest, path, environment):
    with gzip.open(path, "rt", newline="") as stream:
        reader = csv.reader(stream)
        require(next(reader) == list(COLUMNS), "columns")
        cases = [fixture_report(reader, f, manifest["control_pairs_per_fixture"])
                 for f in manifest["fixtures"]]
        require(next(reader, None) is None, "extra records")
    # fixture_report rejects missing, unexpected, delayed or misclassified cases
    # before any success summary can be constructed.
    n = sum(f["counts"]["corrected"] + f["counts"]["refused"] for f in cases)
    require(n == manifest["single_trials"] + manifest["pair_trials"], "activation count")
    return {
        "campaign": manifest["campaign"], "scope": "Development only. No M1 score.",
        "target": manifest["target"], "checkpoint": manifest["checkpoint"],
        "trust": manifest["trust"], "deadline_ns": manifest["deadline_ns"],
        "manifest_sha256": PIN, "trials_sha256": digest(path),
        "source_sha256": {name: digest(ROOT / name) for name in SOURCES},
        "process": environment, "external_digest_bytes_per_file": 32,
        "clean_pairs": sum(f["counts"]["ok"] for f in cases),
        "attempted": n, "activated": n, "unactivated": 0, "query_rejections": n,
        "corrected": sum(f["counts"]["corrected"] for f in cases),
        "refused": sum(f["counts"]["refused"] for f in cases),
        "masked": 0, "silent_wrong": 0, "false_alarms": 0, "contract_violations": 0,
        "timeouts": 0, "harness_failures": 0, "acknowledged_data_loss_bytes": 0,
        "fixtures": cases,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--run", type=Path, help="write to a fresh directory")
    action.add_argument("--check", action="store_true", help="verify the published log and report")
    args = parser.parse_args()
    manifest = plan()
    if args.run:
        args.run.mkdir(parents=True)
        log = args.run / "trials.csv.gz"
        result = report(manifest, log, run(manifest, log))
        (args.run / "table-recovery.json").write_text(json.dumps(result, indent=2) + "\n")
    else:
        saved = json.loads((ROOT / "docs/table-recovery.json").read_bytes())
        result = report(manifest, HERE / "trials.csv.gz", saved["process"])
        require(result == saved, "table recovery evidence changed")
    print({k: result[k] for k in ("clean_pairs", "attempted", "corrected", "refused", "silent_wrong")})


if __name__ == "__main__":
    main()
