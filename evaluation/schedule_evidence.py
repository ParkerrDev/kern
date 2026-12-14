"""Replay every public worker trace while allowing all legal interleavings."""
import argparse
import json
from pathlib import Path
import re

from evaluation.conformance import fixtures
from evaluation.conformance.schedules import replay
from evaluation.contract import require
from evaluation.public_run import ROTATION_RUN, LAYOUT_RUN, CACHE_RUN, AXIOM_RUN, BOUNDS_RUN, ALIAS_RUN, LIFETIME_RUN, ORDERED_RUN, SCHEDULE_RUN, observe, read_run, validate_run

FAMILY = "nondeterminism"


def validate(run, arch):
    validate_run(run, arch, (SCHEDULE_RUN, ORDERED_RUN, LIFETIME_RUN, ALIAS_RUN, BOUNDS_RUN, AXIOM_RUN, CACHE_RUN, LAYOUT_RUN, ROTATION_RUN))
    cases = list(fixtures(FAMILY))
    if run["count"] == SCHEDULE_RUN[0]:
        cases = [c for c in cases if not c["recipe"]["rule"].startswith("ordered-")]
    for case, row in zip(cases, run["observations"], strict=True):
        recipe = case["recipe"]
        expected = dict(id=case["id"], fixture_sha256=case["fixture_sha256"], results=[])
        if recipe["diagnostic"]:
            expected["rejected"] = recipe["diagnostic"]
        else:
            require(re.fullmatch("[0-9a-f]{64}", row.get("program_sha256", "")), "missing program identity")
            expected["program_sha256"] = row["program_sha256"]
        for spec, (status, out, err) in zip(recipe["runs"], row["results"], strict=True):
            result = status, bytes.fromhex(out), bytes.fromhex(err)
            if spec.get("lanes"):
                replay(spec, result)
            else:
                require(result == (spec["status"], spec["stdout"].encode("latin1"),
                                   spec["stderr"].encode("latin1")), "unexpected worker output or status")
            expected["results"].append([status, result[1].hex(), result[2].hex()])
        require(row == expected, "different worker fixture or outcome")


def schedules(log, arch):
    result, env, rows = read_run(log, arch, FAMILY)
    for row in rows:
        for step, spec in zip(row["trace"][1:], row["recipe"]["runs"], strict=True):
            signal = "ignore" if spec.get("auto_reap") else None
            require(step.get("sigchld") == signal and step["interrupt"] is False, "wrong signal policy")
        result["observations"].append(observe(row, env))
    validate(result, arch)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("host", type=Path)
    parser.add_argument("emulated", type=Path)
    args = parser.parse_args()
    print(json.dumps([schedules(args.host, "x86_64"), schedules(args.emulated, "aarch64")], indent=2))
