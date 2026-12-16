"""Replay the three measured selection binaries under Linux user instruction counters."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import tempfile

from evaluation.observe import write_report
from .paired import HERE, SEED, fixture, prepare


def collect(work, cpu, prior, event, baseline="paired"):
    os.sched_setaffinity(0, {cpu})
    filename = {"paired": "operands.json", "operands": "fields.json", "fields": "rows.json"}[baseline]
    reference = json.loads((HERE / filename).read_text())
    programs = prepare(work, prior, True, baseline)
    if programs != reference["programs"]:
        raise ValueError("selection artifacts differ from timed binaries")
    rows = []
    for seed in range(SEED, SEED + 9):
        data, expected = fixture(seed)
        path = work / "input"
        path.write_bytes(data)
        for case in programs:
            with path.open("rb") as stream:
                p = subprocess.run(["perf", "stat", "-x,", "-e", event, work / case], stdin=stream,
                                   capture_output=True, check=True, timeout=10, env=dict(os.environ, LC_ALL="C"))
            if p.stdout != expected:
                raise ValueError(f"incorrect {case} reply")
            count, _, name, _, percent, *_ = p.stderr.decode().strip().split(",")
            if name != event or float(percent) != 100 or not count.isdigit():
                raise ValueError(f"counter unavailable or multiplexed for {case}")
            rows.append([seed, case, int(count)])
    return dict(cpu=cpu, programs=programs, event=event, runs=rows,
                perf=subprocess.check_output(["perf", "--version"], text=True).strip())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cpu", type=int, required=True)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--fields", action="store_const", const="operands", dest="baseline")
    group.add_argument("--rows", action="store_const", const="fields", dest="baseline")
    parser.set_defaults(baseline="paired")
    parser.add_argument("--event", default="cpu_core/instructions/u")
    parser.add_argument("--prior", type=Path, required=True)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(dir="build") as temp:
        write_report(args.output, collect(Path(temp), args.cpu, args.prior.resolve(), args.event, args.baseline))
