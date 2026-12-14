"""Development experiment on task 4. Neither the published program nor scores change."""

import argparse
import itertools
import os
import random
import subprocess
import tempfile
from pathlib import Path

from evaluation.observe import Capture
from evaluation.observe.report import digest
from evaluation.stats.timings import ratios

from .run import HERE, SEED

BRANCH = "if v<prev { out=out+prev-v; } else { out=out+v-prev; }"
MASK = "let d=v-prev;\n      out=out+d-2*bit(d,shr(d,63));"
SIZE = 1048576
N = 31


def fixtures(folder):
    data = {
        "ramp": bytes(range(256)) * (SIZE // 256),
        "alternating": b"\x00\xff" * (SIZE // 2),
        "constant": bytes([42]) * SIZE,
    }
    data.update({f"random-{seed}": random.Random(SEED + seed).randbytes(SIZE) for seed in range(1, 10)})
    paths = {}
    for key, raw in data.items():
        path = folder / key
        path.write_bytes(raw)
        paths[key] = path, sum(abs(a - b) for a, b in itertools.pairwise(raw)), raw[0]
    return paths


def build(folder, observation):
    source = HERE / "program.kn"
    s = source.read_text()
    if s.count(BRANCH) != 1:
        raise ValueError("review the changed baseline first")
    candidate = folder / "masked.kn"
    candidate.write_text(s.replace(BRANCH, MASK))
    programs = {"original": source, "masked": candidate, "C": HERE / "program.c"}
    commands = {}
    for name, path in programs.items():
        flags = ["gcc", "-O3", str(path)] if name == "C" else ["./kern", "build", str(path), "--io", "--opt"]
        out = folder / name
        subprocess.run([*flags, "-o", out], check=True, timeout=30)
        commands[name] = out
        observation.metadata[name] = dict(
            source=digest(path),
            artifact=digest(out),
            bytes=out.stat().st_size,
            flags=[x if x != str(path) else "{source}" for x in flags],
        )
    meter = folder / "measure"
    subprocess.run(["cc", "-O2", "evaluation/distance/measure.c", "-o", meter], check=True, timeout=30)
    return meter, commands


def measure(folder, observation):
    meter, programs = build(folder, observation)
    paths = fixtures(folder)
    observation.metadata.update(
        input_sha256={k: digest(v[0]) for k, v in paths.items()},
        harness=digest(Path(__file__)),
        timer=digest(Path("evaluation/distance/measure.c")),
        compiler=digest(Path("kern")),
        gcc=subprocess.check_output(["gcc", "-dumpfullversion"], text=True).strip(),
        seed=SEED,
        rounds=N,
        warmup=2,
    )
    rng = random.Random(SEED)
    kinds = ("random", "ramp", "constant", "alternating")
    cells = {kind + "/" + peer: [] for kind in kinds for peer in ("original", "C")}
    for block in range(-2, N):
        seed = block % 9 + 1
        jobs = list(itertools.product(kinds, programs))
        rng.shuffle(jobs)
        times = {}
        for kind, name in jobs:
            file, base, initial = paths[f"random-{seed}" if kind == "random" else kind]
            with observation.trial(kind, name, block) as row, file.open("rb") as stdin:
                p = subprocess.run(
                    [meter, programs[name], "4", str(seed)],
                    stdin=stdin,
                    capture_output=True,
                    check=True,
                    timeout=10,
                )
                if p.stdout != f"{base + abs(initial - seed)}\n".encode():
                    raise ValueError(f"wrong output {kind} {name} {seed}")
                wall, cpu, rss = p.stderr.split()
                row.update(wall_ms=float(wall), cpu_ms=float(cpu), peak_kib=int(rss))
                times[kind, name] = float(wall)
        if block >= 0:
            for kind in kinds:
                for peer in ("original", "C"):
                    first = jobs.index((kind, "masked")) < jobs.index((kind, peer))
                    cells[kind + "/" + peer].append(
                        dict(
                            block=str(block),
                            candidate=times[kind, "masked"],
                            baseline=times[kind, peer],
                            candidate_ok=True,
                            baseline_ok=True,
                            first="candidate" if first else "baseline",
                        )
                    )
    return cells


def main(cpu, output):
    with Capture(output, exclude=[cpu]) as observation:
        os.sched_setaffinity(0, {cpu})
        with tempfile.TemporaryDirectory(dir="build") as work:
            cells = measure(Path(work), observation)
        result = ratios(cells, list(cells), False)
        observation.metadata["masked_over_reference"] = result
    print("Task / reference        masked time ratio   simultaneous 95% range")
    for name, r in result["cells"].items():
        lo, hi = r["simultaneous95"]
        print(f"{name:24s} {r['ratio']:8.3f}             {lo:.3f} to {hi:.3f}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cpu", type=int, required=True)
    parser.add_argument("-o", "--output", type=Path, required=True)
    args = parser.parse_args()
    main(args.cpu, args.output)
