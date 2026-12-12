"""Check the public Lean controls without generating candidate results."""

import argparse
import subprocess
import sys

from . import canonical, fixtures, replay


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    select = cli.add_mutually_exclusive_group(required=True)
    select.add_argument("--all", action="store_true")
    select.add_argument("--task")
    mode = cli.add_mutually_exclusive_group()
    mode.add_argument("--isolated", action="store_true")
    mode.add_argument("--manifest-only", action="store_true")
    args = cli.parse_args()
    try:
        model, reference, fixtures_by_id = fixtures()
        if args.task and args.task not in fixtures_by_id:
            cli.error("unknown proof task ID")
        chosen = [fixtures_by_id[args.task]] if args.task else list(fixtures_by_id.values())
        if args.all and not args.isolated and not args.manifest_only:
            evidence = replay(model, reference, [row for row, _ in chosen])
        for row, source in chosen:
            if not args.manifest_only:
                if args.isolated or args.task:
                    evidence = replay(model, source, [row])
                row["reference_check"] = evidence
            print(canonical(row).decode(), flush=True)
    except (ValueError, OSError, subprocess.TimeoutExpired) as exc:
        print(f"proof fixture error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
