"""Compare the same sources before and after extending checked x86 indices."""
import argparse
import json
import os
from pathlib import Path
import random
import shutil
import subprocess
import tempfile

from evaluation.arithmetic.run import collect
from evaluation.diagonal.run import controls
from evaluation.field.run import digest
from evaluation.leaderboard.run import HERE as BOARD, SEED, TASKS, oracle
from evaluation.observe import Capture, write_report
from .study import HERE

DRIVERS = ("program", "candidate")
VERSIONS = ("prior", "current")
TIMER = Path("evaluation/distance/measure.c")


def prepare(folder, task):
    for ext in ("kn", "c", "go"):
        shutil.copyfile(HERE / f"stripe.{ext}", folder / f"fast.{ext}")


def schedule(session):
    for k in range(-1, 18):
        jobs = [(name, mode) for name in DRIVERS for mode in range(len(TASKS))]
        random.Random(f"registers/{session}/{k}").shuffle(jobs)
        for name, mode in jobs:
            reverse = (session + mode + k + DRIVERS.index(name)) % 2
            for version in VERSIONS[::-1] if reverse else VERSIONS:
                yield k, name, mode, k % 9 + 1, version


def drivers(folder, prior, session, cap):
    meter = folder / "driver-meter"
    subprocess.run(["gcc", "-O2", TIMER, "-o", meter], check=True, timeout=30)
    images, inputs, rows = {}, {}, []
    for name in DRIVERS:
        source = BOARD / (name + ".kn")
        images[name] = {"source": digest(source)}
        for version, compiler in zip(VERSIONS, (prior, "./metal"), strict=True):
            exe = folder / (name + version)
            subprocess.run([compiler, "build", source, "--io", "--opt", "-o", exe],
                           check=True, timeout=20)
            images[name][version] = dict(artifact=digest(exe), bytes=exe.stat().st_size)
    frozen = json.loads((BOARD / "results.json").read_text())["inputs"]
    for seed in range(1, 10):
        path = folder / str(seed)
        data = random.Random(SEED + seed).randbytes(1 << 20)
        path.write_bytes(data)
        inputs[str(seed)] = dict(sha256=digest(path), expected=oracle(seed, data))
    if inputs != frozen:
        raise ValueError("driver inputs changed")
    for k, name, mode, seed, version in schedule(session):
        expected = inputs[str(seed)]["expected"][mode]
        with (folder / str(seed)).open("rb") as stream:
            with cap.trial(name + "/" + TASKS[mode], version, k):
                p = subprocess.run([meter, folder / (name + version), str(mode), str(seed)],
                                   stdin=stream if mode == 4 else subprocess.DEVNULL,
                                   capture_output=True, check=True, timeout=20)
        if p.stdout != f"{expected}\n".encode():
            raise ValueError((k, name, mode, seed, version))
        wall, cpu, peak = p.stderr.split()
        rows.append([k, name, mode, seed, version, float(wall), float(cpu), int(peak), expected])
    return dict(images=images, inputs=inputs, timer=digest(meter), runs=rows,
                columns=["block", "driver", "mode", "seed", "version", "wall_ms",
                         "cpu_ms", "peak_kib", "reply"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cpu", type=int, required=True)
    parser.add_argument("--session", type=int, choices=(1, 2), required=True)
    parser.add_argument("--prior", type=Path, required=True)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    os.environ.update(GOMAXPROCS="1", GOFLAGS="-p=1")
    host = args.output.with_suffix(".host.json")
    with tempfile.TemporaryDirectory(dir="build") as tmp, Capture(host, exclude=[args.cpu]) as cap:
        report = collect(Path(tmp), args.session, args.cpu, cap, args.prior,
                         tasks=("edit",), prepare=prepare, checks_for=lambda _: controls())
        report["drivers"] = drivers(Path(tmp), args.prior, args.session, cap)
    report["prior"] = digest(args.prior)
    info = {k: cap.report[k] for k in ("samples", "risks", "gaps", "review")}
    info.update(sha256=digest(host), acceptance="NOT_RUN")
    write_report(args.output, dict(report, host_observation=info))
