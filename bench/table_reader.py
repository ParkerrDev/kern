"""Replay the pinned KTB1 reader and compare verified results on identical bytes."""
import argparse
import csv
import gc
import io
import random
import subprocess
import sys
import time
import tracemalloc
from binascii import crc32
from hashlib import sha256
from importlib import import_module
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory

from forms import query, storage, table

from .table_storage import ROOT, samples

BASE = "dd98abb29abcf831d55ceec0543a6d2db925126e"
PINS = {
    "storage.py": "8e7c8f5197acc8afe3eefef6a0f3571b6791136e486f0d5333fc534074b5ba4b",
    "table.py": "6f60c2a80e9eab11eaf8401e8853555dc266dc8115bcc9608f5f9a90139e4be4",
    "query.py": "2a9a6e0ba7eb4a1624ffc5fec8830a064839d5b8dfdccd7d0c0ea3d20940b70b",
}
REPORT = ROOT / "docs/table-reader.csv"
ROUNDS = 10
QUERIES = {
    "series": ["data ?site=north sum(temp)", "data *"],
    "random64": ["data min(b) max(b)"],
    "labels": ["data region count() -count"],
    "desktop": ["data program sum(bytes) -sum_bytes"],
    "tokens": ["data ?format=Kern kind sum(o200k_base)"],
    "full": ["data ?id>=64000 max(a)", "data count()"],
}


def baseline():
    with TemporaryDirectory() as tmp:
        directory = Path(tmp) / "_previous_ktb1"
        directory.mkdir()
        (directory / "__init__.py").touch()
        for filename, digest in PINS.items():
            content = subprocess.check_output(
                ["git", "show", f"{BASE}:forms/{filename}"], cwd=ROOT, timeout=15,
            )
            if sha256(content).hexdigest() != digest:
                raise ValueError(f"unexpected baseline for {filename}")
            (directory / filename).write_bytes(content)
        sys.path.insert(0, tmp)
        try:
            return import_module("_previous_ktb1.storage"), import_module("_previous_ktb1.query")
        finally:
            sys.path.pop(0)


def values(result):
    return result.columns, result.types, result.rows


def decoded(read, data):
    try:
        result = read(data)
    except ValueError:
        return None
    return values(result)


def variants(body, rng):
    for bit in rng.sample(range(len(body) * 8), min(128, len(body) * 8)):
        i, shift = divmod(bit, 8)
        yield body[:i] + bytes([body[i] ^ (1 << shift)]) + body[i + 1:]
    for size in rng.sample(range(len(body)), min(32, len(body))):
        yield body[:size]


def differential(previous):
    rng = random.Random(153)
    accepted = rejected = 0
    for name, original in samples():
        body = storage.encode(original)[:-4]
        for index, changed in enumerate(variants(body, rng)):
            blob = changed + crc32(changed).to_bytes(4, "little")
            expected = decoded(previous.decode, blob)
            actual = decoded(storage.decode, blob)
            try:
                count = query.evaluate_stored("data count()", blob).rows[0][0]
            except ValueError:
                count = None
            if actual != expected or count != (None if expected is None else len(expected[2])):
                raise ValueError(f"{name} mutant {index} disagrees with {BASE}")
            if actual is None:
                rejected += 1
            else:
                columns, _, rows = actual
                if values(table.Table(columns, rows)) != actual:
                    raise ValueError(f"{name} mutant {index} failed table validation")
                accepted += 1
    print(f"Resealed variants agreed on {accepted} valid and {rejected} invalid frames.")


def inputs():
    for name, original in samples():
        yield name, original, ["", *QUERIES.get(name, [])]
    rng = random.Random(4211)
    rows = tuple((i, *(rng.getrandbits(64) - (1 << 63) for _ in range(3)))
                 for i in range(65536))
    yield "full", table.Table(("id", "a", "b", "c"), rows), QUERIES["full"]


def readers(previous, old_query, expression):
    if not expression:
        return {"previous": previous.decode, "current": storage.decode}
    return {
        "previous": lambda data: old_query.evaluate(expression, {"data": previous.decode(data)}),
        "full": lambda data: query.evaluate(expression, {"data": storage.decode(data)}),
        "projected": lambda data: query.evaluate_stored(expression, data),
    }


def measure(readers, data, expected):
    def check(result):
        if values(result) != expected:
            raise ValueError("reader changed columns, types or rows")

    peaks, timings = {}, {label: [] for label in readers}
    for label, read in readers.items():
        check(read(data))
        gc.collect()
        tracemalloc.start()
        try:
            result = read(data)
            peaks[label] = tracemalloc.get_traced_memory()[1]
        finally:
            tracemalloc.stop()
        check(result)
        del result
    # Alternate forward and reverse order, rotating the first reader.
    labels = list(readers)
    for i in range(ROUNDS):
        if i % 2 == 0:
            labels = labels[1:] + labels[:1]
        for label in (reversed(labels) if i % 2 else labels):
            read = readers[label]
            start = time.perf_counter_ns()
            result = read(data)
            timings[label].append(time.perf_counter_ns() - start)
            check(result)
            del result
    for label, times in timings.items():
        yield [label, peaks[label], median(times), *times]


def report(previous, old_query, check):
    output = io.StringIO()
    writer = csv.writer(output, lineterminator="\n")
    writer.writerow(["case", "query", "sha256", "reader", "peak_python_bytes", "median_ns",
                     *(f"run_{i + 1}_ns" for i in range(ROUNDS))])
    for name, original, expressions in inputs():
        blob = storage.encode(original)
        digest = sha256(blob).hexdigest()
        for expression in expressions:
            expected = values(query.evaluate(expression, {"data": original}) if expression else original)
            implementations = readers(previous, old_query, expression)
            if check:
                for read in implementations.values():
                    if values(read(blob)) != expected:
                        raise ValueError(f"{name} {expression} readers disagree")
                continue
            for row in measure(implementations, blob, expected):
                writer.writerow([name, expression, digest, *row])
                print(name, expression or "decode", *row[:3], flush=True)
    if not check:
        REPORT.write_bytes(output.getvalue().encode())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="compare results and mutated inputs without timing")
    args = parser.parse_args()
    previous, old_query = baseline()
    if args.check:
        differential(previous)
    report(previous, old_query, args.check)


if __name__ == "__main__":
    main()
