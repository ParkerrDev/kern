"""Measure one fixed-trip expansion separately from the cross-language study."""
import argparse
import datetime
import json
import os
from pathlib import Path
import statistics
import subprocess
import tempfile

from evaluation.observe import Capture, write_report
from .run import HERE, SEED, SOURCES, TIMER, fixture, sha


def expand(source):
    """Insert one index at a time, keeping the same strict comparison for ties."""
    begin = source.index("    var i = 0;")
    end = source.index("    return acks[3];", begin)
    body = ["    acks[0] = load32(input, start);"]
    for i in range(1, 7):
        body.append(f"    let v{i} = load32(input, start + {4 * i});")
        for j in range(i, 0, -1):
            indent = "    " + "  " * (i - j)
            body.append(f"{indent}if acks[{j-1}] > v{i} {{")
            body.append(f"{indent}  acks[{j}] = acks[{j-1}];")
        body.append("    " + "  " * i + f"acks[0] = v{i};")
        for j in range(1, i + 1):
            indent = "    " + "  " * (i - j)
            body.append(f"{indent}}} else {{ acks[{j}] = v{i}; }}")
    return source[:begin] + "\n".join(body) + "\n" + source[end:]


def prepare(work):
    source = SOURCES[0]
    new = work / "unrolled.metl"
    new.write_text(expand(source.read_text()))
    subprocess.run(["cc", "-O2", TIMER, "-o", work / "timer"], check=True, timeout=30)
    programs = {}
    for name, path in (("loop", source), ("unrolled", new)):
        exe = work / name
        subprocess.run(["./metal", "build", path, "--io", "--opt", "-o", exe], check=True, timeout=30)
        programs[name] = dict(source=sha(path.read_bytes()), artifact=sha(exe.read_bytes()), bytes=exe.stat().st_size)
    return programs


def measure(work, cpu, capture):
    os.sched_setaffinity(0, {cpu})
    programs = prepare(work)
    ref = json.loads((HERE / "results.json").read_text())
    inputs = []
    answers = []
    for seed in range(SEED, SEED + 9):
        data, expected = fixture(seed)
        inputs.append(dict(seed=seed, input=sha(data), output=sha(expected)))
        (work / str(seed)).write_bytes(data)
        answers.append(expected)
    if inputs != ref["inputs"]:
        raise ValueError("different cases from the quorum study")
    capture.metadata.update(date=str(datetime.date.today()), cpu=cpu, programs=programs, inputs=inputs,
                            metal_sha256=sha(Path("metal").read_bytes()), timer=sha((work / "timer").read_bytes()),
                            columns=["block", "seed", "program", "wall_ms", "cpu_ms", "peak_kib"])
    runs = []
    for block in range(-2, 18):
        # Each input sees both orders because it recurs nine blocks later.
        seed = SEED + block % 9
        for name in (("loop", "unrolled") if block % 2 == 0 else ("unrolled", "loop")):
            with (work / str(seed)).open("rb") as stream, capture.trial("Expansion", name, block) as trial:
                result = subprocess.run([work / "timer", work / name], stdin=stream, capture_output=True,
                                        check=True, timeout=10)
                if result.stdout != answers[block % 9]:
                    raise ValueError(f"incorrect decisions in {name} on seed {seed}")
                wall, process, rss = result.stderr.split()
                trial.update(wall_ms=float(wall), cpu_ms=float(process), peak_kib=int(rss))
                runs.append([block, seed, name, float(wall), float(process), int(rss)])
    return dict(capture.metadata, runs=runs)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cpu", type=int, required=True)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    host = args.output.with_name(args.output.name + ".host.json")
    with tempfile.TemporaryDirectory(dir="build") as temp, Capture(host, exclude=[args.cpu]) as observation:
        report = measure(Path(temp), args.cpu, observation)
    summary = observation.report
    report["host_observation"] = dict(sha256=sha(host.read_bytes()), samples=summary["samples"],
                                      risks=summary["risks"], gaps=summary["gaps"], review=summary["review"],
                                      acceptance="NOT_RUN")
    write_report(args.output, report)
    for label, program in report["programs"].items():
        times = [r[3] for r in report["runs"] if r[0] >= 0 and r[2] == label]
        print(label, program["bytes"], "bytes,", statistics.median(times), "ms")
