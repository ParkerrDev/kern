"""Run an observed command, measure Kern, or inspect an existing trace."""

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

from . import Capture
from .compiler import run, summarize
from .report import audit


def inspect(path, processes, meter):
    record = audit(path, private=bool(processes))
    if meter:
        from .power import wall

        print(json.dumps(wall(meter, record["window"]), indent=2))
    elif processes:
        print(json.dumps(record["processes"][:processes], indent=2))
    else:
        print(
            json.dumps(
                {
                    k: record[k]
                    for k in ("review", "acceptance", "risks", "gaps", "samples", "window", "changes")
                },
                indent=2,
            )
        )
        print("Sensor                                                 low      median       high    readings")
        for key, value in record["metrics"].items():
            if value and not key.split("/")[0].removeprefix("cpu").isdigit():
                print(
                    f"{key:54s} {value['low']:9.2f} {value['median']:9.2f} {value['high']:9.2f}  n={value['n']}"
                )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(required=True, dest="mode")
    paired = commands.add_parser("compare")
    paired.add_argument("file", type=Path)
    paired.add_argument("--peer", required=True, help="a language name or all for a single comparison family")
    report = commands.add_parser("report")
    report.add_argument("file", type=Path)
    details = report.add_mutually_exclusive_group()
    details.add_argument("--meter", type=Path, help="external wall power CSV in unix_ns,watts")
    details.add_argument("--processes", type=int, default=0, help="show top N observed processes locally")
    for mode in ("self", "run"):
        command = commands.add_parser(mode)
        command.add_argument("-o", "--output", type=Path, required=True)
        command.add_argument("--interval-ms", type=int, default=1000)
        command.add_argument(
            "--cpu", type=int, help="pin workload and keep observer off this physical core if possible"
        )
        if mode == "self":
            command.add_argument("--rounds", type=int, default=31)
        else:
            command.add_argument("command", nargs=argparse.REMAINDER)
    args = parser.parse_args()
    if args.mode == "compare":
        from .compare import compare

        print(json.dumps(compare(args.file, args.peer), allow_nan=False, indent=2))
        return 0
    if args.mode == "report":
        inspect(args.file, args.processes, args.meter)
        return 0
    target = [] if args.cpu is None else [args.cpu]
    if target and args.cpu not in os.sched_getaffinity(0):
        parser.error("CPU unavailable")
    if args.mode == "self" and not 3 <= args.rounds <= 10000:
        parser.error("choose between 3 and 10000 rounds")
    if args.mode == "run":
        argv = args.command[1:] if args.command[:1] == ["--"] else args.command
        if not argv:
            parser.error("supply a command")
    try:
        with Capture(args.output, period=args.interval_ms, exclude=target) as session:
            if target:
                os.sched_setaffinity(0, target)
            if args.mode == "self":
                session.metadata = run(session, args.rounds)
                session.metadata["costs"] = summarize(session.trials)
            else:
                with session.trial("external", "command", 0) as row:
                    with subprocess.Popen(argv) as child:
                        _, status, usage = os.wait4(child.pid, 0)
                        child.returncode = os.waitstatus_to_exitcode(status)
                        row.update(
                            exit=child.returncode,
                            pid=child.pid,
                            user_s=usage.ru_utime,
                            system_s=usage.ru_stime,
                            peak_kib=usage.ru_maxrss,
                            major_faults=usage.ru_majflt,
                            minor_faults=usage.ru_minflt,
                            input_blocks=usage.ru_inblock,
                            output_blocks=usage.ru_oublock,
                            voluntary_switches=usage.ru_nvcsw,
                            involuntary_switches=usage.ru_nivcsw,
                        )
                    if row["exit"]:
                        raise subprocess.CalledProcessError(row["exit"], argv)
    except subprocess.CalledProcessError as failure:
        return failure.returncode if failure.returncode > 0 else 128 - failure.returncode
    if args.mode == "self":
        print("stage                       median us        low us       high us")
        for name, entry in session.metadata["costs"].items():
            v = entry["wall_ns"]
            print(f"{name:24s} {v['median'] / 1000:12.2f} {v['low'] / 1000:12.2f} {v['high'] / 1000:12.2f}")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, RuntimeError, KeyError, EOFError) as e:
        sys.exit(f"Observation unavailable. {e}")
