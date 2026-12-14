"""Check every public borrowing outcome, including binary equality after erasure."""
import argparse
import json
from pathlib import Path

from evaluation.public_run import ROTATION_RUN, LAYOUT_RUN, CACHE_RUN, AXIOM_RUN, BOUNDS_RUN, ALIAS_RUN, observe, read_run, validate_exact, validate_run

FAMILY = "aliasing"


def validate(run, arch):
    validate_run(run, arch, (ALIAS_RUN, BOUNDS_RUN, AXIOM_RUN, CACHE_RUN, LAYOUT_RUN, ROTATION_RUN))
    validate_exact(run, FAMILY)


def borrows(log, arch):
    result, env, rows = read_run(log, arch, FAMILY)
    result["observations"] = [observe(row, env) for row in rows]
    validate(result, arch)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("host", type=Path)
    parser.add_argument("emulated", type=Path)
    args = parser.parse_args()
    print(json.dumps([borrows(args.host, "x86_64"), borrows(args.emulated, "aarch64")], indent=2))
