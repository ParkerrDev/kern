"""Refresh the clamp comparison from a completed wide run and its local log."""

import argparse
from datetime import datetime, timezone
from hashlib import sha256
import json
import math
from pathlib import Path
import re

REPORT = Path("bench/clamp-recheck.json")
RESULTS = Path("build/compare.json")


def validate(report):
    # A missing tool must never silently narrow the published comparison.
    previous = json.loads(Path("bench/results.json").read_bytes())
    rows = report["results"]
    if rows.keys() != previous.keys() or not re.fullmatch("[a-f0-9]{40}", report["revision"]):
        raise ValueError("Incomplete clamp field or missing build revision")
    for name, row in rows.items():
        old = previous[name]
        if row.keys() != old.keys() or row["source_tokens"] != old["source_tokens"]:
            raise ValueError(f"Review the clamp source for {name}")
        compiled = old["build_ms"] is not None
        if compiled != (row["elf_bytes"] is not None) or compiled != (row["build_ms"] is not None):
            raise ValueError(f"Unexpected build mode for {name}")
        for key, count in (("build_ms", 7 if compiled else 0), ("run_us", 50), ("rss_at_output_kib", 7)):
            values = row[key] if count else []
            if len(values) != count or not all(math.isfinite(x) and x > 0 for x in values):
                raise ValueError(f"Missing or invalid {key} for {name}")
        if compiled and (type(row["elf_bytes"]) is not int or row["elf_bytes"] <= 0):
            raise ValueError(f"Invalid executable size for {name}")
    return rows


def load():
    report = json.loads(REPORT.read_bytes())
    validate(report)
    return report


def collect(host, revision):
    raw = RESULTS.read_bytes()
    if not host["window"]["completed"] or host["metadata"]["sha256"] != sha256(raw).hexdigest():
        raise ValueError("The host report does not match this clamp run")
    report = dict(
        revision=revision,
        finished=datetime.fromtimestamp(host["window"]["stop_unix_ns"] / 1e9, timezone.utc).isoformat(),
        risks=host["risks"],
        results=json.loads(raw),
    )
    expected = {}
    for name, row in validate(report).items():
        for group, key, divisor in (("build", "build_ms", 1e6), ("startup", "run_us", 1e3)):
            if row[key] is None:
                continue
            expected[group, name, -1] = None
            for i, value in enumerate(row[key]):
                expected[group, name, i] = value * divisor
        expected["memory", name, 0] = row["rss_at_output_kib"]
    for trial in host["trials"]:
        key = trial["group"], trial["case"], trial["block"]
        if key not in expected or not trial["completed"]:
            raise ValueError(f"Unexpected or failed clamp trial {key}")
        value = expected.pop(key)
        if key[0] == "memory":
            if value != trial["rss_kib"]:
                raise ValueError("Clamp memory samples changed")
        elif value is not None and round(value) != trial["wall_ns"]:
            raise ValueError("Clamp timing changed")
    if expected:
        raise ValueError("Incomplete clamp trials")
    return report


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("host", type=Path)
    cli.add_argument("revision")
    args = cli.parse_args()
    result = collect(json.loads(args.host.read_bytes()), args.revision)
    REPORT.write_text(json.dumps(result, indent=2) + "\n")
