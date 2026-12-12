"""Read a protected plan and one independently validated observation projection."""

import argparse
import json
import sys

from . import effort, load, require, timings


def analyze(plan, data, directory):
    target = plan["target"]
    if target == "programs":
        return effort.programs(plan, data)
    if target in {"M1-AGENT", "M1-ATTACK"}:
        return effort.analyze(plan, data, directory)
    require(target in {*timings.LATENCY_MS, "paired", "M1-RUN"}, "unsupported estimator")
    return timings.analyze(plan, data, directory)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan")
    parser.add_argument("observations")
    parser.add_argument("--plan-sha256", required=True)
    parser.add_argument("--contract", help="directory with v0.1.0 inputs")
    args = parser.parse_args()
    try:
        plan, digest = load(args.plan, args.plan_sha256)
        data, source = load(args.observations)
        require(args.contract or plan["target"] in {"paired", "programs"},
                "this target requires --contract")
        result = analyze(plan, data, args.contract)
        report = dict(target=plan["target"], plan_sha256=digest, observations_sha256=source,
                      scope="descriptive calculation only", result=result)
        print(json.dumps(report, sort_keys=True, allow_nan=False, indent=2))
    except (KeyError, ValueError, TypeError, OSError, ArithmeticError) as exc:
        print(f"statistics refused: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
