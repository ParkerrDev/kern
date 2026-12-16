"""Compare a compiler change and two matched seven-voter algorithms separately."""
import argparse
import datetime
import itertools
import json
import os
from pathlib import Path
import platform
import statistics
import struct
import subprocess
import tempfile

from evaluation.observe import Capture, write_report
from .run import HERE, SEED, TIMER, fixture, sha

CASES = ("prior", "shift", "pomar", "middle", "peer")


def schedule(reverse, operands=False):
    # All cyclic shifts of a row and its reverse balance positions and
    # ordered neighbours for each input, including the first and last.
    rows = [tuple(CASES[(i + j) % 5] for j in (0, 1, 4, 2, 3)) for i in range(5)]
    rows += [row[::-1] for row in rows]
    if operands:
        rows = list(itertools.permutations(("baseline", "middle", "peer"))) * 3
    if reverse:
        rows.reverse()
    for block in range(-2, 9 * len(rows)):
        for case in rows[block // 9]:
            yield block, SEED + block % 9, case


def prepare(work, prior, operands, baseline="paired"):
    reference = json.loads((HERE / "results.json").read_text())
    programs = {}
    subprocess.run(["cc", "-O2", TIMER, "-o", work / "timer"], check=True, timeout=30)
    cases = ("baseline", "middle", "peer") if operands else CASES
    for case in cases:
        name = "middle" if case in ("baseline", "middle", "peer") else "decisions"
        metal = case not in ("pomar", "peer")
        source = HERE / (name + (".metl" if metal else ".pmr"))
        if metal:
            cmd = [prior if case in ("prior", "baseline") else "./metal", "build", source, "--io", "--opt"]
        else:
            cmd = ["pomar", "build", source, "--release", "--cc=clang"]
        exe = work / case
        subprocess.run([*cmd, "-o", exe], check=True, timeout=120)
        programs[case] = dict(source=sha(source.read_bytes()), artifact=sha(exe.read_bytes()),
                              bytes=exe.stat().st_size)
    if operands:
        previous = json.loads((HERE / f"{baseline}.json").read_text())["programs"]
        expected = {"baseline": previous["middle"]["artifact"], "peer": previous["peer"]["artifact"]}
    else:
        expected = {"prior": reference["artifacts"]["metal"], "pomar": reference["artifacts"]["pomar"]}
    for case, digest in expected.items():
        if programs[case]["artifact"] != digest:
            raise ValueError(f"original {case} executable changed")
    # Independent order, tie and short-stream controls before timing.
    rows = list(itertools.permutations(range(1, 8)))
    rows.extend(itertools.product((0, 1, 0xffffffff), repeat=7))
    rows = list(itertools.islice(itertools.cycle(rows), 65536))
    data = b"".join(struct.pack("<7I", *r) for r in rows)
    answer = b"".join(struct.pack("<I", sorted(r)[3]) for r in rows)
    for case in cases:
        for n in (0, 1):
            p = subprocess.run([work / case], input=data[:len(data)-n], capture_output=True, timeout=10)
            if (p.returncode, p.stdout) != (n, answer[:len(answer)-8192*n]):
                raise ValueError(f"{case} failed control with {n} missing bytes")
    return programs


def measure(work, prior, cpu, reverse, capture, operands=False, baseline="paired"):
    os.sched_setaffinity(0, {cpu})
    programs = prepare(work, prior, operands, baseline)
    inputs, answers = [], {}
    for seed in range(SEED, SEED + 9):
        data, answers[seed] = fixture(seed)
        (work / str(seed)).write_bytes(data)
        inputs.append(dict(seed=seed, input=sha(data), output=sha(answers[seed])))
    if inputs != json.loads((HERE / "results.json").read_text())["inputs"]:
        raise ValueError("different fixtures")
    capture.metadata.update(date=str(datetime.date.today()), cpu=cpu, reverse=reverse, inputs=inputs,
                            programs=programs, timer=sha((work / "timer").read_bytes()),
                            system=platform.release(), metal=sha(Path("metal").read_bytes()),
                            prior=sha(prior.read_bytes()), compilers={
                                c: subprocess.check_output([c, "--version"], text=True).splitlines()[0]
                                for c in ("pomar", "clang", "cc")},
                            columns=["block", "seed", "case", "wall_ms", "cpu_ms", "peak_kib"])
    runs = []
    for block, seed, case in schedule(reverse, operands):
        with (work / str(seed)).open("rb") as data, capture.trial("Seven", case, block) as trial:
            p = subprocess.run([work / "timer", work / case], stdin=data, capture_output=True,
                               check=True, timeout=10)
            if p.stdout != answers[seed]:
                raise ValueError(f"wrong reply from {case} for {seed}")
            wall, process, rss = p.stderr.split()
            trial.update(wall_ms=float(wall), cpu_ms=float(process), peak_kib=int(rss))
            runs.append([block, seed, case, float(wall), float(process), int(rss)])
    return dict(capture.metadata, runs=runs)


def summary(report):
    by_case = {k: {} for k in report["programs"]}
    for block, _, case, wall, *_ in report["runs"]:
        if block >= 0:
            by_case[case][block] = wall
    for k, times in by_case.items():
        print(k, report["programs"][k]["bytes"], statistics.median(times.values()))
    comparisons = [("middle", "peer")]
    if "baseline" in by_case:
        comparisons.append(("middle", "baseline"))
    else:
        comparisons.extend((("shift", "prior"), ("shift", "pomar"), ("middle", "shift")))
    for a, b in comparisons:
        ratios = [t / by_case[b][i] for i, t in by_case[a].items()]
        print(a, b, statistics.median(ratios), sum(r < 1 for r in ratios))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cpu", type=int, required=True)
    parser.add_argument("--prior", type=Path, required=True)
    parser.add_argument("--operands", action="store_true", help="compare only direct selection")
    parser.add_argument("--baseline", choices=("paired", "operands", "fields"), default="paired",
                        help="direct selection report that pins the earlier executable")
    parser.add_argument("--reverse", action="store_true")
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if not args.operands and args.baseline != "paired":
        parser.error("--baseline requires --operands")
    host = args.output.with_suffix(".host.json")
    with tempfile.TemporaryDirectory(dir="build") as temp, Capture(host, exclude=[args.cpu]) as capture:
        result = measure(Path(temp), args.prior.resolve(), args.cpu, args.reverse, capture,
                         args.operands, args.baseline)
    info = capture.report
    result["host_observation"] = dict(sha256=sha(host.read_bytes()), samples=info["samples"],
                                      risks=info["risks"], gaps=info["gaps"], review=info["review"],
                                      acceptance="NOT_RUN")
    write_report(args.output, result)
    summary(result)
