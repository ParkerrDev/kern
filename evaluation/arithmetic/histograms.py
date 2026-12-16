"""Compare two compilers on three complete, checked numeric histogram commands."""
import argparse
from collections import Counter
import json
import os
from pathlib import Path
import random
from statistics import median
import subprocess
import tempfile

from evaluation.field.run import TIMER, digest, sha
from evaluation.observe import Capture, write_report
from .check import HERE

FIELDS_REV = "5197164549c3cca31bbb14a01600968ad44dc3b0"
FIELDS_SHA = "8a1ca9b611cf510110f8f759ae272603881abf4f2b5f1614f9c4d76b4e7fa25b"
PROGRAMS = {"records": (Path("evaluation/cli/records.kn"), ["2"]),
            "stream": (Path("evaluation/cli/stream.kn"), ["2"]),
            "fields": (Path("utilities/lfields.kn"), ["count", "1"])}
SIZES = (4096, 262144)
LABELS = ("prior", "metal")


def fixture(session, size):
    rng = random.Random(f"counts/{session}/{size}")
    counts = Counter()
    raw = bytearray()
    for _ in range(size):
        key = rng.randrange(1000)
        counts[key] += 1
        raw.extend(f"{key},200,1\n".encode())
    csv = "".join(f"{k} {counts[k]}\n" for k in sorted(counts)).encode()
    tsv = "".join(f"{k}\t{v}\n" for k, v in counts.items()).encode()
    return {"csv": (bytes(raw), csv), "tsv": (bytes(raw).replace(b",", b"\t"), tsv)}


def schedule(session):
    for size in SIZES:
        for k in range(-1, 12):
            tasks = list(PROGRAMS)
            random.Random(f"counts/{session}/{size}/{k}").shuffle(tasks)
            for task in tasks:
                rng = random.Random(f"{session}/{task}/{size}/{k//2}")
                first = (rng.randrange(2)+k) % 2
                for index in (first, 1-first):
                    yield size, k, task, LABELS[index]


def measure(timer, cmd, path, expected):
    with path.open("rb") as stream:
        run = subprocess.run([timer, *cmd], stdin=stream, capture_output=True, check=True, timeout=30)
    if run.stdout != expected or not run.stderr.startswith(b"\nKERN_TIME "):
        raise ValueError((cmd, sha(run.stdout), sha(expected), run.stderr[:80]))
    start, stop, _, user, system, rss, minor, major, switches, status = map(int, run.stderr.split()[1:])
    if status or stop <= start:
        raise ValueError((cmd, status, stop-start))
    return [stop-start, user+system, rss, minor, major, switches]


def measured_fields(work):
    src = PROGRAMS["fields"][0]
    if digest(src) == FIELDS_SHA:
        return src
    data = subprocess.check_output(["git", "show", f"{FIELDS_REV}:{src}"], timeout=30)
    if sha(data) != FIELDS_SHA:
        raise ValueError("historical lfields source differs")
    target = work / src.name
    target.write_bytes(data)
    return target


def collect(work, session, cpu, prior, capture):
    os.sched_setaffinity(0, {cpu})
    timer = work / "meter"
    subprocess.run(["gcc", "-O2", TIMER, "-o", timer], check=True, timeout=30)
    compilers = {"prior": prior, "metal": Path("metal").resolve()}
    programs, inputs, files, rows = {}, {}, {}, []
    for task, (src, _) in PROGRAMS.items():
        if task == "fields":
            src = measured_fields(work)
        programs[task] = {"source": digest(src)}
        for label, compiler in compilers.items():
            exe = work / (task+label)
            subprocess.run([compiler, "build", src, "--io", "--opt", "-o", exe], check=True, timeout=30)
            programs[task][label] = dict(artifact=digest(exe), bytes=exe.stat().st_size)
    for size in SIZES:
        for fmt, (raw, expected) in fixture(session, size).items():
            path = work / (fmt+str(size))
            path.write_bytes(raw)
            files[size, fmt] = path, expected
            inputs[path.name] = dict(input=sha(raw), output=sha(expected))
    for size, k, task, label in schedule(session):
        path, expected = files[size, "tsv" if task == "fields" else "csv"]
        with capture.trial(f"{task}/{size}", label, k):
            stats = measure(timer, [work / (task+label), *PROGRAMS[task][1]], path, expected)
        rows.append([size, k, task, label, *stats])
    return dict(session=session, cpu=cpu, nice=os.nice(0), timer=digest(timer), inputs=inputs,
                programs=programs, compilers={k: digest(p) for k, p in compilers.items()},
                columns=["size", "block", "task", "label", "wall_ns", "cpu_us", "rss_kib",
                         "minor_faults", "major_faults", "involuntary_switches"], runs=rows)


def summarize():
    for session in (1, 2):
        data = json.loads((HERE / f"counts{session}.json").read_text())
        print(session, "rows task prior_ms metal_ms paired_ratio second eleventh lower")
        for n in SIZES:
            for task in PROGRAMS:
                times = {(k, label): ns for size, k, t, label, ns, *_ in data["runs"]
                         if (size, t) == (n, task) and k >= 0}
                ratios = sorted(times[k, "metal"]/times[k, "prior"] for k in range(12))
                costs = [median(times[k, label] for k in range(12))/1e6 for label in LABELS]
                print(n, task, *(round(x, 4) for x in (*costs, median(ratios), ratios[1], ratios[-2])),
                      sum(r < 1 for r in ratios))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prior", type=Path)
    parser.add_argument("--cpu", type=int)
    parser.add_argument("--session", choices=(1, 2), type=int)
    parser.add_argument("output", nargs="?", type=Path)
    args = parser.parse_args()
    if not any(v is not None for v in vars(args).values()):
        summarize()
    elif None in vars(args).values():
        parser.error("provide prior, cpu, session and output together")
    else:
        host = args.output.with_suffix(".host.json")
        with tempfile.TemporaryDirectory(dir="build") as tmp, Capture(host, exclude=[args.cpu]) as cap:
            data = collect(Path(tmp), args.session, args.cpu, args.prior.resolve(), cap)
        info = cap.report
        data["host_observation"] = dict(sha256=digest(host), samples=info["samples"], risks=info["risks"],
                                        gaps=info["gaps"], review=info["review"], acceptance="NOT_RUN")
        write_report(args.output, data)
