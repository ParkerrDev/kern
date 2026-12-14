"""Extract the public shift observations from complete local conformance logs."""
import argparse
import json
from pathlib import Path
import re

from evaluation.conformance import fixtures
from evaluation.contract import require
from evaluation.public_run import ROTATION_RUN, LAYOUT_RUN, CACHE_RUN, AXIOM_RUN, BOUNDS_RUN, ALIAS_RUN, LIFETIME_RUN, ORDERED_RUN, SCHEDULE_RUN, PATTERN_RUN, SHIFT_RUN, read_run, validate_run


def shifts(log, expected_arch):
    result, _, rows = read_run(log, expected_arch, "shifts")
    for row in rows:
        build, run = row["trace"]
        require(build["status"] == 0 and build["source_sha256"] == row["recipe"]["source_sha256"]
                and build["artifact_sha256"] == row["artifact_sha256"], "inconsistent shift build")
        result["observations"].append(dict(
            id=row["id"], fixture_sha256=row["fixture_sha256"],
            artifact_sha256=row["artifact_sha256"], exit=run["status"],
            stdout_hex=run["stdout_hex"], stderr_hex=run["stderr_hex"]))
    validate(result, expected_arch)
    return result


def validate(run, arch):
    validate_run(run, arch, (SHIFT_RUN, PATTERN_RUN, SCHEDULE_RUN, ORDERED_RUN, LIFETIME_RUN, ALIAS_RUN, BOUNDS_RUN, AXIOM_RUN, CACHE_RUN, LAYOUT_RUN, ROTATION_RUN))
    for case, row in zip(fixtures("shifts"), run["observations"], strict=True):
        expected, = case["recipe"]["runs"]
        require(re.fullmatch("[0-9a-f]{64}", row["artifact_sha256"])
                and case["id"] == row["id"] and case["fixture_sha256"] == row["fixture_sha256"],
                "different public shift fixture")
        require(row["exit"] == expected["status"]
                and row["stdout_hex"] == expected["stdout"].encode().hex()
                and row["stderr_hex"] == expected["stderr"].encode().hex(), "different shift outcome")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("host", type=Path)
    parser.add_argument("emulated", type=Path)
    args = parser.parse_args()
    print(json.dumps([shifts(args.host, "x86_64"), shifts(args.emulated, "aarch64")], indent=2))
