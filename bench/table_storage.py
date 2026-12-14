"""Compare whole files and decoding into the same validated Table type."""
import argparse
import csv
import io
import random
import statistics
import sys
import time
from hashlib import sha256
from pathlib import Path

from compression import zstd

from forms import storage, table

from .form_tables import datasets
from .forms.binary import CODECS, COMPRESSED

ROOT = Path(__file__).resolve().parents[1]
SIZES = ROOT / "docs/table-storage.csv"
TIMES = ROOT / "docs/table-decode.csv"


def measurements(filename, numbers):
    with (ROOT / "docs" / filename).open(newline="", encoding="utf-8") as stream:
        rows = csv.reader(stream)
        columns = tuple(next(rows))
        return table.Table(columns, tuple(
            tuple(int(x) if name in numbers else x for x, name in zip(row, columns, strict=True))
            for row in rows
        ))


def samples():
    yield from datasets()
    yield "limits64", table.Table(("id", "note", "unknown"), (
        (-(1 << 63), None, None), (0, "", None), ((1 << 63) - 1, "東京", None),
    ))
    yield "empty", table.Table(("id", "name"), ())
    yield "series", table.Table(("time", "site", "temp", "pressure"), tuple(
        (1_770_000_000 + 60*i, ("north", "east", "west")[i % 3],
         187 + i//57 % 20, None if i % 17 == 0 else 1007 - i % 7)
        for i in range(4096)
    ))
    rng = random.Random(5473)
    yield "random64", table.Table(("a", "b", "c", "d"), tuple(
        tuple(rng.getrandbits(64) - (1 << 63) for _ in range(4)) for _ in range(4096)
    ))
    yield "labels", table.Table(("name", "text", "region"), tuple(
        (f"part-{n:05}", "東京" if n % 8 else None, f"zone-{n % 107}") for n in range(4096)
    ))
    yield "desktop", measurements("desktop.csv", {"bytes"})
    yield "tokens", measurements("form-tokens.csv", {"bytes", "o200k_base", "cl100k_base", "p50k_base"})


def codecs():
    return {
        "Kern text": (lambda t: table.encode(t).encode(), lambda b: table.parse(b.decode())),
        "KTB1": (storage.encode, storage.decode),
        "KTB1 zstd": (lambda t: zstd.compress(storage.encode(t)),
                      lambda b: storage.decode(zstd.decompress(b))),
        **CODECS, **COMPRESSED,
    }


def measure(name, original, trials):
    files = []
    for label, (write, read) in codecs().items():
        data = write(original)
        if read(data) != original or data != write(original):
            raise ValueError(f"{name} {label} changed the data or produced unstable bytes")
        files.append((label, read, data, []))
    rng = random.Random(name)
    for _ in range(trials):
        order = files.copy()
        rng.shuffle(order)
        for label, read, data, times in order:
            start = time.perf_counter_ns()
            result = read(data)
            times.append(time.perf_counter_ns() - start)
            if result != original:
                raise ValueError(f"{name} {label} changed during the timed run")
            del result
    for label, _, data, times in files:
        yield [name, label, len(original.rows), len(original.columns),
               len(data), sha256(data).hexdigest()], times


def reports(trials):
    sizes, timings = io.StringIO(), io.StringIO()
    records = csv.writer(sizes, lineterminator="\n")
    times = csv.writer(timings, lineterminator="\n")
    records.writerow(["case", "format", "rows", "columns", "bytes", "sha256"])
    times.writerow(["case", "format", "median_ns", *[f"run_{i+1}_ns" for i in range(trials)]])
    for name, original in samples():
        for row, measurements in measure(name, original, trials):
            records.writerow(row)
            if measurements:
                times.writerow([*row[:2], statistics.median(measurements), *measurements])
    return sizes.getvalue().encode(), timings.getvalue().encode()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="recheck bytes and fidelity without timing")
    args = parser.parse_args()
    sizes, timings = reports(0 if args.check else 7)
    if args.check:
        if SIZES.read_bytes() != sizes:
            sys.exit("file measurements differ from docs/table-storage.csv")
        print("All measured table files reproduced and decoded exactly.")
    else:
        SIZES.write_bytes(sizes)
        TIMES.write_bytes(timings)


if __name__ == "__main__":
    main()
