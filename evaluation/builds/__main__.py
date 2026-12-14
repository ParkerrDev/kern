"""Inspect all BS-BUILD plans or run the fast and optimized development controls."""

import argparse
import json
from pathlib import Path
import subprocess
import sys

from . import ROOT, checked, expand, inventory
from .runner import execute
from .verify import verify


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_mutually_exclusive_group()
    actions.add_argument("--inventory", action="store_true", help="print fresh plan digests for review")
    actions.add_argument("--show", action="store_true", help="print expanded plans with all catalog fields")
    actions.add_argument("--run", action="store_true", help="execute unscored developer controls")
    actions.add_argument("--verify", type=Path, help="check a complete development trace")
    parser.add_argument("--case", action="append", help="select an exact catalog ID, repeat as needed")
    parser.add_argument("--trials", type=int, default=2)
    parser.add_argument("--compiler", type=Path, default=ROOT / "kern")
    args = parser.parse_args()
    try:
        if args.inventory:
            if args.case:
                parser.error("--inventory covers all 80 templates")
            print(json.dumps(inventory(*expand()), sort_keys=True, indent=2))
            return 0
        meta, plans = checked()
        if args.verify:
            if args.case:
                parser.error("--verify uses the selection recorded in the trace")
            print(json.dumps(verify(args.verify.read_bytes(), meta, plans), sort_keys=True))
            return 0
        if args.case:
            chosen = set(args.case)
            plans = [p for p in plans if p["catalog"]["id"] in chosen]
            if len(plans) != len(args.case):
                parser.error("unknown or repeated BS-BUILD case")
        if args.run:
            if args.case and any(p["development"] != "runnable" for p in plans):
                print("Blocked selection. Inspect --show for exact reasons.", file=sys.stderr)
                return 3
            report = execute(meta, plans, args.compiler, args.trials)
            print(json.dumps(report, sort_keys=True, separators=(",", ":")))
            return 1 if report["errors"] else 0
        if args.show:
            print(json.dumps(dict(meta=meta, plans=plans), sort_keys=True, indent=2))
        else:
            summary = inventory(meta, plans)
            print(json.dumps(dict(cells=summary["cells"], acceptance_status="NOT_RUN",
                                  runnable=sum(p["development"] == "runnable" for p in plans),
                                  scored=False), sort_keys=True, indent=2))
        return 0
    except (OSError, ValueError, TypeError, KeyError, IndexError, subprocess.SubprocessError) as exc:
        print(f"build controls: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
