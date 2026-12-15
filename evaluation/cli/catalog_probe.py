"""Replay a catalog or annotation retest with counters outside the timing runs."""
import argparse
import json
from pathlib import Path
import subprocess
import tempfile

from evaluation.cli import annotations, catalog, index_probe, paired


def probe(root, frozen, suite=catalog):
    _, fixture = suite.inputs(root)
    totals = {}
    for name, path in (("Previous", "previous.kn"), ("SlopLang", "utilities/lgrep.kn")):
        text, fields = index_probe.instrument((frozen / path).read_text(), True)
        source, executable = root / (name + ".kn"), root / name
        source.write_text(text)
        subprocess.run([frozen / "slop", "build", source, *suite.study.flags, "-o", executable], check=True)
        for key, command in suite.commands().items():
            pattern = root / command[name][-1].removeprefix("/")
            if paired.digest(pattern) != fixture[key]["pattern_sha256"]:
                raise ValueError(f"unexpected patterns for {key}")
            with (root / command["stdin"]).open("rb") as stream:
                result = subprocess.run([executable, *command[name][1:-1], pattern], stdin=stream,
                                        capture_output=True, check=True, timeout=60)
            paired.verify(result.stdout, key, fixture[key])
            totals.setdefault(key, {})[name] = dict(zip(fields, map(int, result.stderr.split()), strict=True))
    return totals


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--frozen", required=True, type=Path)
    parser.add_argument("--annotations", action="store_true", help="use localized symbol annotations")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(dir="build") as work:
        suite = annotations if args.annotations else catalog
        print(json.dumps(probe(Path(work), args.frozen.resolve(), suite), indent=2))
