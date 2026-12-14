"""Compare two local builds of lgrep and lfind against the pinned public tree."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import time

from evaluation.blood.published import CORPUS, ROOT, WORK, digest, find_cases, fixture_files, grep_cases


def warmup(argv):
    # A zombie keeps its Linux I/O counters until the parent reaps it.
    with subprocess.Popen(argv, cwd=WORK, stdout=subprocess.PIPE) as child:
        data = child.stdout.read()
        os.waitid(os.P_PID, child.pid, os.WEXITED | os.WNOWAIT)
        counters = dict(line.split(": ") for line in Path(f"/proc/{child.pid}/io").read_text().splitlines())
        if child.wait():
            raise RuntimeError(f"{argv[0]} exited {child.returncode}")
    return data, int(counters["syscw"])


def compare(label, sides, paths, pairs, count):
    tool, *args = sides["kern"]
    commands = {name: [path/tool[1:], *args] for name, path in paths.items()}
    display = [*args[:-count], "@files.txt"] if tool == "/lgrep" else args
    row = dict(case=label, args=display, sides={})
    for name, argv in commands.items():
        data, writes = warmup(argv)
        output = dict(bytes=len(data), sha256=hashlib.sha256(data).hexdigest(), lines=data.count(b"\n"))
        if row.setdefault("output", output) != output:
            raise ValueError(f"{label} warmup differs")
        row["sides"][name] = dict(binary=digest(argv[0]), bytes=argv[0].stat().st_size, writes=writes, ns=[])
    for i in range(pairs):
        for name in reversed(commands) if i % 2 else commands:
            start = time.perf_counter_ns()
            data = subprocess.check_output(commands[name], cwd=WORK)
            elapsed = time.perf_counter_ns() - start
            if hashlib.sha256(data).hexdigest() != row["output"]["sha256"]:
                raise ValueError(f"{label} output changed in pair {i+1}")
            row["sides"][name]["ns"].append(elapsed)
    for name, argv in commands.items():
        if row["sides"][name]["binary"] != digest(argv[0]):
            raise ValueError(f"{name} binary changed")
    return row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("before", type=Path, help="directory holding the prior lgrep and lfind binaries")
    parser.add_argument("--after", type=Path, default=ROOT/"build")
    parser.add_argument("--cpu", type=int, required=True)
    parser.add_argument("--pairs", type=int, default=6)
    selection = parser.add_mutually_exclusive_group()
    selection.add_argument("--row", type=int, choices=range(1, 9), help="one-based published row")
    selection.add_argument("--tool", choices=("lfind", "lgrep"), help="all published rows for one tool")
    args = parser.parse_args()
    if args.pairs < 1 or args.cpu not in os.sched_getaffinity(0):
        parser.error("choose an available CPU and a positive pair count")
    os.sched_setaffinity(0, {args.cpu})
    files = fixture_files()
    paths = {"before": args.before.resolve(), "after": args.after.resolve()}
    cases = [*grep_cases(files), *find_cases()]
    rows = [compare(label, sides, paths, args.pairs, len(files))
            for i, (label, _, sides) in enumerate(cases, 1)
            if args.row in (None, i) and args.tool in (None, sides["kern"][0][1:])]
    print(json.dumps(dict(scored=False, fixture=CORPUS, host=os.uname().release,
                          cpu=args.cpu, pairs=args.pairs, data=rows), indent=2))


if __name__ == "__main__":
    main()
