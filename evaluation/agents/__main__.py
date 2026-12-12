"""Inspect public assignments or replay synthetic token-accounting controls."""
import argparse
from collections import Counter
import json
import sys

from evaluation.stats import load, require

from . import SUITES, assignments, plan, policy_digest, program_controls
from .controls import batch
from .transcript import validate


POLICY = "ba4af5c4516bd9ce680d4e0e3e0b16936a9180a2b8bae5d1a34184f2a1585992"
MONITOR = "07194d30f6272fbd0d08393310e1635b049ef6f18d3ff793767db34c4e404168"


def report(data, monitor_pin, details):
    summaries, evidence = validate(data, monitor_pin)
    activity = Counter()
    for row in evidence.values():
        for field in ("wall_ms", "model_ms", "tool_ms", "overlap_ms", "tool_calls", "invocations",
                      "unsuccessful_tool_calls", "repair_attempts", "raw_tool_tokens"):
            activity[field] += row[field]
    result = dict(purpose="public-synthetic", scored=False, status="NOT_RUN", policy_sha256=POLICY,
                  monitor_sha256=monitor_pin, templates=len(plan()["tasks"]), assignments=len(evidence),
                  synthetic_activity=activity, synthetic_static_tokens=program_controls(),
                  synthetic_accounting={s: summaries[s]["overall"] for s in SUITES},
                  targets={t: "NOT_RUN" for t in ("M1-AGENT", "M1-ATTACK", "X-SLOP100", "X-TOKENS")})
    if details:
        result.update(synthetic_by_stratum=summaries, synthetic_by_assignment=evidence)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    commands.add_parser("plan", help="emit the development policy and all 400 public slots")
    commands.add_parser("example", help="emit the complete artificial monitor and public event streams")
    control = commands.add_parser("control", help="replay the pinned artificial batch in memory")
    check = commands.add_parser("check", help="validate an exported synthetic batch")
    check.add_argument("batch")
    check.add_argument("--monitor-sha256", required=True, help="independent digest of the canonical monitor array")
    for cmd in (control, check):
        cmd.add_argument("--details", action="store_true", help="include each assignment, task and model stratum")
    args = parser.parse_args()
    try:
        require(policy_digest() == POLICY, "unexpected public control plan")
        if args.action == "plan":
            result = dict(policy_sha256=POLICY, policy=plan(), assignments=list(assignments()))
        elif args.action == "example":
            result = batch()
        elif args.action == "control":
            result = report(batch(), MONITOR, args.details)
        else:
            data, _ = load(args.batch)
            result = report(data, args.monitor_sha256, args.details)
    except (OSError, KeyError, TypeError, ValueError, UnicodeError, RecursionError) as err:
        print(f"invalid public control batch ({err})", file=sys.stderr)
        return 1
    print(json.dumps(result, ensure_ascii=True, allow_nan=False, sort_keys=True, separators=(",", ":")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
