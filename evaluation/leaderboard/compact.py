"""Verify the shorter five-job submission separately from the timed index."""
import argparse
import csv
import io
import json
from pathlib import Path
import random
import subprocess
import sys
import tempfile

import tiktoken

from bench.recount import ENCODINGS
from .run import HERE, SEED, digest, oracle

SOURCE = HERE / "compact.kn"
REPORT = Path("docs/driver-tokens.csv")


def counts(sample):
    if tiktoken.__version__ != sample["tiktoken"] or tiktoken.__version__ != "0.14.0":
        raise ValueError("Use tiktoken 0.14.0")
    entries = dict(sample["entries"])
    entries["Metal · compact"] = {"source": str(SOURCE)}
    output = io.StringIO()
    table = csv.writer(output, lineterminator="\n")
    table.writerow(["encoding", "implementation", "source_tokens", "unindented_tokens", "source", "sha256"])
    for name in ENCODINGS:
        codec = tiktoken.get_encoding(name)
        for label, entry in entries.items():
            raw = Path(entry["source"]).read_bytes()
            text = raw.decode()
            count = len(codec.encode(text))
            if label in sample["entries"]:
                if digest(raw) != entry["sha256"] or (name == ENCODINGS[0] and count != entry["tokens"]):
                    raise ValueError(f"Published submission changed for {label}")
            bare = "".join(line.lstrip(" \t") for line in text.splitlines(keepends=True))
            title = "Metal · timed" if label == "Kern" else label
            table.writerow([name, title, count, len(codec.encode(bare)), entry["source"], digest(raw)])
    return output.getvalue()


def verify(binary, sample):
    for seed in range(1, 10):
        stream = random.Random(SEED + seed).randbytes(1 << 20)
        answers = oracle(seed, stream)
        if sample["inputs"][str(seed)] != dict(expected=answers, sha256=digest(stream)):
            raise ValueError(f"Changed fixture for seed {seed}")
        for mode, expected in enumerate(answers):
            result = subprocess.run([binary, str(mode), str(seed)], input=stream if mode == 4 else b"",
                                    capture_output=True, check=True, timeout=15)
            if result.stdout != f"{expected}\n".encode():
                raise ValueError(f"Wrong output for seed {seed}, mode {mode}")
        for size in (0, 1, 32767, 32768, len(stream) - 1):
            short = subprocess.run([binary, "4", str(seed)], input=stream[:size], capture_output=True, timeout=15)
            if short.returncode != 1 or short.stdout:
                raise ValueError(f"Expected a clean rejection for {size} bytes, seed {seed}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler", default="./kern")
    parser.add_argument("--check", action="store_true", help="compare with the published CSV")
    args = parser.parse_args()
    sample = json.loads((HERE / "results.json").read_bytes())
    table = counts(sample)
    with tempfile.TemporaryDirectory() as folder:
        binary = Path(folder) / "driver"
        subprocess.run([args.compiler, "build", SOURCE, "--io", "--opt", "-o", binary], check=True, timeout=30)
        verify(binary, sample)
    if args.check:
        if REPORT.read_bytes() != table.encode():
            raise SystemExit("Recount with python -m evaluation.leaderboard.compact")
    else:
        sys.stdout.buffer.write(table.encode())


if __name__ == "__main__":
    main()
