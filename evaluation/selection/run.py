"""Balanced serial comparison of fixed-width stream transformations."""
import argparse
import hashlib
import os
from pathlib import Path
import platform
import subprocess
import tempfile

import tiktoken

from evaluation.observe import Capture, write_report
from .programs import CASES, inputs, write_sources

NAMES = ("prior", "metal", "c", "go")
EVENT = "cpu_core/instructions/u"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def schedule(reverse):
    rows = [[NAMES[(i+j) % 4] for j in (0, 1, 3, 2)] for i in range(4)]
    return rows[::-1] if reverse else rows


def invoke(command, work, data=None):
    with (work / (data or "empty")).open("rb") as stream, (work / "reply").open("wb") as reply:
        return subprocess.run(command, cwd=work, stdin=stream, stdout=reply,
                              stderr=subprocess.PIPE, timeout=90)


def task(case, work, prior, capture, reverse, enc):
    write_sources(case, work)
    data, expected = inputs(case, 16, 9229 + int(reverse))
    for key, value in (("full", data), ("short", data[:-1]), ("empty", b"")):
        (work / key).write_bytes(value)
    commands = {
        "prior": [prior, "build", "program.metl", "--io", "--opt"],
        "metal": [Path("metal").resolve(), "build", "program.metl", "--io", "--opt"],
        "c": ["clang", "-O3", "-s", "program.c"],
        "go": ["go", "build", "-trimpath", "-o", "go", "program.go"],
    }
    programs = {}
    for name, ext in zip(NAMES, ("metl", "metl", "c", "go")):
        if name != "go":
            commands[name].extend(["-o", name])
        source = (work / ("program." + ext)).read_bytes()
        invoke(commands[name], work).check_returncode()
        binary = (work / name).read_bytes()
        programs[name] = dict(tokens=len(enc.encode(source.decode())), source=digest(source),
                              artifact=digest(binary), bytes=len(binary))
        for key, status, answer in (("short", 1, expected[:-32768]), ("empty", 0, b""), ("full", 0, expected)):
            p = invoke(["./" + name], work, key)
            if p.returncode != status or (work / "reply").read_bytes() != answer:
                raise ValueError((case.name, name, key, p.returncode, p.stderr))
    runs = []
    for mode, repeats in (("build", 1), ("empty", 3), ("full", 3)):
        for block, order in enumerate(schedule(reverse) * repeats):
            for name in order:
                build = mode == "build"
                if build:
                    (work / name).unlink()
                command = commands[name] if build else ["./" + name]
                with capture.trial(case.name + "/" + mode, name, block) as trial:
                    p = invoke(["../timer", *command], work, None if build else mode)
                    p.check_returncode()
                    wall, cpu, rss = p.stderr.split()
                    trial.update(wall_ms=float(wall), cpu_ms=float(cpu), peak_kib=int(rss))
                if build and digest((work / name).read_bytes()) != programs[name]["artifact"]:
                    raise ValueError("nonrepeatable build")
                if (work / "reply").read_bytes() != (expected if mode == "full" else b""):
                    raise ValueError("incorrect timed output")
                runs.append([mode, block, name, float(wall), float(cpu), int(rss)])
    for name in NAMES:
        p = invoke(["perf", "stat", "-x,", "-e", EVENT, "./" + name], work, "full")
        p.check_returncode()
        count, _, event, _, pct, *_ = p.stderr.decode().strip().split(",")
        if event != EVENT or float(pct) != 100 or (work / "reply").read_bytes() != expected:
            raise ValueError("invalid instruction run")
        programs[name]["instructions"] = int(count)
    return dict(input=digest(data), output=digest(expected), programs=programs, runs=runs)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cpu", type=int, required=True)
    parser.add_argument("--prior", type=Path, required=True)
    parser.add_argument("--reverse", action="store_true")
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    os.environ.update(GOMAXPROCS="1", GOFLAGS="-p=1", LC_ALL="C")
    host = args.output.with_suffix(".host.json")
    enc = tiktoken.get_encoding("o200k_base")
    results = {}
    with tempfile.TemporaryDirectory(dir="build") as folder, Capture(host, exclude=[args.cpu]) as capture:
        os.sched_setaffinity(0, {args.cpu})
        root = Path(folder)
        subprocess.run(["cc", "-O2", "evaluation/distance/measure.c", "-o", root / "timer"], check=True)
        for case in reversed(CASES) if args.reverse else CASES:
            results[case.name] = task(case, root / case.name, args.prior.resolve(), capture, args.reverse, enc)
            print(case.name, flush=True)
        versions = {tool: subprocess.check_output([tool, "version" if tool == "go" else "--version"],
                                                   text=True).splitlines()[0]
                    for tool in ("clang", "clang-format", "go", "cc", "perf")}
    info = capture.report
    report = dict(cpu=args.cpu, reverse=args.reverse, event=EVENT, programs=results,
                  kernel=platform.release(), versions=versions, tokenizer=enc.name, tiktoken=tiktoken.__version__,
                  prior=digest(args.prior.read_bytes()), metal=digest(Path("metal").read_bytes()),
                  columns=["mode", "block", "name", "wall_ms", "cpu_ms", "peak_kib"],
                  host_observation=dict(sha256=digest(host.read_bytes()), samples=info["samples"],
                                        risks=info["risks"], gaps=info["gaps"], review=info["review"],
                                        acceptance="NOT_RUN"))
    write_report(args.output, report)


if __name__ == "__main__":
    main()
