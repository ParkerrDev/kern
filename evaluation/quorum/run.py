"""Measure the real Kova Raft quorum call and three direct implementations."""
import argparse
import datetime
import hashlib
import os
from pathlib import Path
import platform
import random
import struct
import subprocess
import tempfile

from evaluation.observe import Capture, write_report

HERE = Path("evaluation/quorum")
RAFT = Path("build/raft")
REVISION = "a411f60b3f94867a30a831dd49ee006108e6f8cf"
RAFT_SHA256 = "ce0d7717c82c1d1f2be4f83e337b33663b084f5504db5ec44b034cc786251019"
SEED = 78233
ROUNDS = 15
WARMUP = 2
TIMER = Path("evaluation/distance/measure.c")
SOURCES = [HERE / path for path in ("decisions.metl", "decisions.pmr", "kova.toml", "src/main.kova")]
NAMES = ("Metal", "Pomarlang", "Kova", "Kova Raft")


def sha(data):
    return hashlib.sha256(data).hexdigest()


def raft_digest():
    files = [RAFT / "kova.toml", *sorted((RAFT / "src").rglob("*.kova"))]
    return sha("".join(f"{path} {sha(path.read_bytes())}\n" for path in files).encode())


def fixture(seed):
    # One row per independent seven-voter configuration. Zero means no ack.
    rng = random.Random(seed)
    rows = [(0,) * 7, (9,) * 7, (0, 0, 0, 0, 6, 7, 8), (0, 0, 0, 1, 2, 3, 4),
            (0xffffffff,) * 4 + (0, 0, 0)]
    raw = rng.randbytes(28 * (65536 - len(rows)))
    rows.extend(tuple(x if x % 8 else 0 for x in row) for row in struct.iter_unpack("<7I", raw))
    data = b"".join(struct.pack("<7I", *row) for row in rows)
    answer = b"".join(struct.pack("<I", sorted(row, reverse=True)[3]) for row in rows)
    return data, answer


def jobs():
    rng = random.Random(SEED)
    for block in range(-WARMUP, ROUNDS):
        for name in rng.sample(NAMES, len(NAMES)):
            yield block, name


def measure(cpu, work, capture):
    os.sched_setaffinity(0, {cpu})
    if raft_digest() != RAFT_SHA256:
        raise ValueError("Use kovalang-org/raft at " + REVISION)
    commands = [
        ["cc", "-O2", TIMER, "-o", work / "timer"],
        ["./metal", "build", SOURCES[0], "--io", "--opt", "-o", work / "metal"],
        ["pomar", "build", SOURCES[1], "--release", "--cc=clang", "-o", work / "pomar"],
        ["kova", "build", "--release", "--out-dir=" + str(work), HERE],
    ]
    for cmd in commands:
        subprocess.run(cmd, check=True, timeout=120)
    programs = dict(zip(NAMES, (["metal"], ["pomar"], ["decisions"], ["decisions", "raft"]), strict=True))
    data = dict(date=str(datetime.date.today()), system=platform.release(), cpu=cpu,
                model=next(line.split(":")[1].strip() for line in Path("/proc/cpuinfo").read_text().splitlines()
                           if line.startswith("model name")),
                seed=SEED, rounds=ROUNDS, warmup=WARMUP, raft=REVISION, raft_sha256=raft_digest(),
                sources={str(path): sha(path.read_bytes()) for path in [*SOURCES, TIMER]},
                compilers={name: subprocess.check_output([name, "--version"], text=True).splitlines()[0]
                           for name in ("kova", "pomar", "clang", "cc")},
                metal_sha256=sha(Path("metal").read_bytes()),
                builds=[[str(arg).replace(str(work), "{dir}") for arg in cmd] for cmd in commands],
                programs=programs, artifacts={file.name: sha(file.read_bytes()) for file in work.iterdir()
                                              if file.is_file()}, inputs=[], runs=[],
                columns=["block", "program", "wall_ms", "cpu_ms", "peak_kib"])
    answers = []
    for i in range(9):
        buf, answer = fixture(SEED+i)
        (work / str(i)).write_bytes(buf)
        answers.append(answer)
        data["inputs"].append(dict(seed=SEED+i, input=sha(buf), output=sha(answer)))
    capture.metadata.update({k: v for k, v in data.items() if k != "runs"})
    for block, name in jobs():
        exe, *args = programs[name]
        with (work / str(block % 9)).open("rb") as stream, capture.trial("Quorum", name, block) as trial:
            result = subprocess.run([work / "timer", work / exe, *args], stdin=stream,
                                    capture_output=True, timeout=10, check=True)
            if result.stdout != answers[block % 9]:
                raise ValueError(f"Incorrect committed indexes for {name} in block {block}")
            wall, process, rss = result.stderr.split()
            trial.update(wall_ms=float(wall), cpu_ms=float(process), peak_kib=int(rss))
            data["runs"].append([block, name, float(wall), float(process), int(rss)])
    return data


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cpu", type=int, required=True)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    host = args.output.with_name(args.output.name + ".host.json")
    with tempfile.TemporaryDirectory(dir="build") as temp, Capture(host, exclude=[args.cpu]) as observation:
        report = measure(args.cpu, Path(temp), observation)
    summary = observation.report
    report["host_observation"] = dict(sha256=sha(host.read_bytes()), samples=summary["samples"],
                                      risks=summary["risks"], gaps=summary["gaps"], review=summary["review"],
                                      acceptance="NOT_RUN")
    write_report(args.output, report)
