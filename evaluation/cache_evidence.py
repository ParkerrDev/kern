"""Check conditional reuse and forced rechecks in complete cross-target runs."""
import argparse
import json
from pathlib import Path

from evaluation.public_run import ROTATION_RUN, LAYOUT_RUN, CACHE_RUN, observe, read_run, validate_exact, validate_run

FAMILY = "cache_invalidation"


def validate(run, arch):
    validate_run(run, arch, (CACHE_RUN, LAYOUT_RUN, ROTATION_RUN))
    validate_exact(run, FAMILY)


def sessions(log, arch):
    result, env, rows = read_run(log, arch, FAMILY)
    result["observations"] = [observe(row, env) for row in rows]
    validate(result, arch)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("host", type=Path)
    parser.add_argument("emulated", type=Path)
    args = parser.parse_args()
    print(json.dumps([sessions(args.host, "x86_64"), sessions(args.emulated, "aarch64")], indent=2))
