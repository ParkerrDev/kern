"""Extract complete closed-domain observations, including exact diagnostic codes and output bytes."""
import argparse
import json
from pathlib import Path

from evaluation.public_run import ROTATION_RUN, LAYOUT_RUN, CACHE_RUN, AXIOM_RUN, BOUNDS_RUN, ALIAS_RUN, LIFETIME_RUN, ORDERED_RUN, SCHEDULE_RUN, PATTERN_RUN, observe, read_run, validate_exact, validate_run

FAMILY = "pattern_exhaustiveness"


def validate(run, arch):
    validate_run(run, arch, (PATTERN_RUN, SCHEDULE_RUN, ORDERED_RUN, LIFETIME_RUN, ALIAS_RUN, BOUNDS_RUN, AXIOM_RUN, CACHE_RUN, LAYOUT_RUN, ROTATION_RUN))
    validate_exact(run, FAMILY)


def patterns(log, arch):
    result, env, rows = read_run(log, arch, FAMILY)
    result["observations"] = [observe(row, env) for row in rows]
    validate(result, arch)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("host", type=Path)
    parser.add_argument("emulated", type=Path)
    args = parser.parse_args()
    print(json.dumps([patterns(args.host, "x86_64"), patterns(args.emulated, "aarch64")], indent=2))
