"""Run local public development cases or verify log integrity and accounting."""
import argparse
import json
from pathlib import Path
from evaluation.fuzz.campaign import TARGETS, check, clean, run


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    collect = commands.add_parser("run")
    collect.add_argument("target", choices=[*TARGETS, "all"])
    collect.add_argument("directory", type=Path)
    collect.add_argument("--start", type=int, default=0)
    collect.add_argument("--count", type=int, required=True)
    verify = commands.add_parser("check")
    verify.add_argument("logs", type=Path, nargs="+")
    args = parser.parse_args()
    ok = True
    if args.action == "run":
        if args.start < 0 or args.count < 1:
            parser.error("start must be nonnegative and count must be positive")
        args.directory.mkdir(parents=True, exist_ok=False)
        targets = TARGETS if args.target == "all" else [args.target]
        for target in targets:
            path = args.directory / (target + ".jsonl.gz")
            observed = run(path, target, args.start, args.count)
            actual, summary = check(path)
            ok &= target == actual and observed == summary and clean(summary)
            print(json.dumps({target: summary}, sort_keys=True), flush=True)
    else:
        for path in args.logs:
            target, summary = check(path)
            print(json.dumps({target: summary}, sort_keys=True))
            ok &= clean(summary)
    return int(not ok)


if __name__ == "__main__":
    raise SystemExit(main())
