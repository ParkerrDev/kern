"""Expand the public kernel catalog, emit inputs, or compare functional outputs."""

import argparse
from pathlib import Path
import sys

from . import canonical, catalog, check, emit, fixture, manifest, SUITES


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    selection = cli.add_mutually_exclusive_group(required=True)
    selection.add_argument("--all", action="store_true")
    selection.add_argument("--core", action="store_true")
    selection.add_argument("--suite", choices=SUITES)
    selection.add_argument("--case", action="append", default=[])
    mode = cli.add_mutually_exclusive_group()
    mode.add_argument("--emit", type=Path, metavar="NEW_INPUT_DIRECTORY")
    mode.add_argument("--check", type=Path, metavar="OBSERVED_OUTPUT_DIRECTORY")
    args = cli.parse_args()
    try:
        cases = catalog()
        if set(args.case) - {c["id"] for c in cases}:
            cli.error("unknown case ID")
        selected = [c for c in cases if args.all or (args.core and c["core_performance_case"])
                    or c["suite_id"] == args.suite or c["id"] in args.case]
        if args.emit:
            args.emit.mkdir()
        for case in selected:
            vectors = fixture(case)
            record = manifest(case, vectors)
            if args.emit:
                emit(args.emit / case["id"], vectors)
            if args.check:
                check(args.check / case["id"], vectors)
                record["functional_outputs_matched"] = len(vectors)
            print(canonical(record).decode())
    except (OSError, ValueError) as exc:
        print(f"kernel fixture error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
