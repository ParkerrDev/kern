"""Compare two schedules for expanding palindromic substrings."""
import argparse
import itertools
import os
from pathlib import Path
import random
import subprocess
import tempfile

import tiktoken

from evaluation.field.cases import answer, fixtures
from evaluation.field.run import TIMER, digest, example, measure, validate
from evaluation.field.volume import jobs
from evaluation.observe import Capture, write_report

HERE = Path(__file__).parent
TASK = "palindromes"
NAMES = [name + "." + ext for name in ("centers", "steps") for ext in ("kn", "c", "go")]


def schedule(session, size, block):
    rng = random.Random(f"centers/{session}/{size}/{block//6}")
    names = rng.sample(NAMES, 6)
    return [names[(block+i) % 6] for i in (0, 1, 5, 2, 4, 3)]


def controls():
    yield [], 0
    for text, value in fixtures(TASK):
        yield [text], value
    for n in range(10):
        texts = ["".join(s) for s in itertools.product("ab", repeat=n)]
        yield texts, sum(answer(TASK, t) for t in texts)
    for text in ("a"*256, "ab"*128, "abc"*85+"a"):
        yield [text], answer(TASK, text)


def prepare(work):
    enc = tiktoken.get_encoding("o200k_base")
    programs = {}
    checks = list(controls())
    for name in NAMES:
        path = HERE / name
        exe = work / name
        cmd = {".kn": ["./metal", "build", path, "--io", "--opt", "-o", exe],
               ".c": ["gcc", "-O3", path, "-o", exe],
               ".go": ["go", "build", "-trimpath", "-o", exe, path]}[path.suffix]
        subprocess.run(cmd, check=True, timeout=90)
        for args, result in checks:
            validate(exe, args, result)
        programs[name] = dict(source=digest(path), artifact=digest(exe), bytes=exe.stat().st_size,
                              tokens=len(enc.encode(path.read_text())))
    return programs


def collect(work, session, cpu, capture):
    os.sched_setaffinity(0, {cpu})
    timer = work / "meter"
    subprocess.run(["gcc", "-O2", TIMER, "-o", timer], check=True, timeout=30)
    programs = prepare(work)
    rows = []
    for task, block, _, args, y in jobs(session):
        if task != TASK:
            continue
        for data, value in (example(task, "Batch", block, session), (args, y)):
            size = len(data)
            for name in schedule(session, size, block):
                with capture.trial(str(size), name, block):
                    counters, out = measure(timer, [work / name, *data])
                    if out != f"{value}\n".encode():
                        raise ValueError((size, name, block))
                rows.append([size, block, name, *counters, value])
    return dict(metal=digest(Path("metal")), timer=digest(timer), cpu=cpu, session=session,
                programs=programs, tiktoken=tiktoken.__version__, encoding="o200k_base",
                go=subprocess.check_output(["go", "version"], text=True).strip(),
                gcc=subprocess.check_output(["gcc", "--version"], text=True).splitlines()[0],
                columns=["size", "block", "name", "wall_ns", "cpu_us", "rss_kib",
                         "minor_faults", "major_faults", "involuntary_switches", "reply"], runs=rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cpu", type=int, required=True)
    parser.add_argument("--session", type=int, choices=(1, 2), required=True)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    os.environ.update(GOMAXPROCS="1", GOFLAGS="-p=1")
    host = args.output.with_suffix(".host.json")
    with tempfile.TemporaryDirectory(dir="build") as temp, Capture(host, exclude=[args.cpu]) as capture:
        report = collect(Path(temp), args.session, args.cpu, capture)
    info = capture.report
    report["host_observation"] = dict(sha256=digest(host), samples=info["samples"], risks=info["risks"],
                                      gaps=info["gaps"], review=info["review"], acceptance="NOT_RUN")
    write_report(args.output, report)
