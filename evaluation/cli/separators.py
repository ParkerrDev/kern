"""Unscored repeated-text correctness checks on the pinned Rust library."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess

from evaluation.blood import published
from evaluation.cli import regex


JOBS = {
    "field": ("tree", r"\b(\w+)(?<!_): (?=[a-z])\1\b(?!:)"),
    "scope": ("tree", r"(?<!\w)(\w+)(?<!_)::(?=[a-z])\1\b"),
    "assignment": ("tree", r"(?<= )(\w+)(?<!\d) = (?!_)\1\b"),
    "range": ("tree", r"(?<!\d)(\d+)\b\.\.\b\1(?!\d)"),
    "words": ("tree", r"\b([a-z]+)(?<!s)\s+(?!a)\1\b"),
    "path": ("tree", r"(?<=/)(\w+)(?<!_)/(?=[a-z])\1(?!\w)"),
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lgrep", type=Path, required=True)
    parser.add_argument("--bgrep", type=Path, required=True)
    args = parser.parse_args()
    tools = {"Metal": args.lgrep.resolve(strict=True), "Blood": args.bgrep.resolve(strict=True)}

    def fingerprints():
        return {name: published.digest(path) for name, path in tools.items()}

    hashes = fingerprints()
    paths = published.fixture_files()
    inputs, expected = regex.inputs(published.WORK, paths, JOBS)
    for key, commands in regex.pcre_commands(JOBS).items():
        target = expected[key]
        for name, exe in tools.items():
            flags = commands["SlopLang" if name == "Metal" else name][1:]
            argv = [exe, *flags, *paths]
            result = subprocess.run(argv, cwd=published.WORK, capture_output=True, timeout=90,
                                    stdin=subprocess.DEVNULL, env={"LC_ALL": "C", "PATH": os.defpath})
            if (result.returncode != int(not target["count"]) or result.stderr or
                    result.stdout.count(b"\n") != target["count"] or
                    sha256(result.stdout).hexdigest() != target["sha256"]):
                raise ValueError((key, name, result.returncode, result.stderr[:200],
                                  result.stdout.count(b"\n"), target))
    if paths != published.fixture_files() or hashes != fingerprints():
        raise ValueError("inputs changed during replay")
    for key, (_, pattern) in JOBS.items():
        expected[key]["pattern"] = pattern
    print(json.dumps(dict(scored=False, binaries=hashes, inputs=inputs, matched=expected),
                     sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
