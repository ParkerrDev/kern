"""Local gzip search comparisons on the six existing Zstandard source inputs."""
from argparse import ArgumentParser
import gzip
from hashlib import sha256
from itertools import permutations
import json
import os
from pathlib import Path
import platform
from random import Random
from subprocess import DEVNULL, run
from tempfile import TemporaryDirectory
import zlib

from evaluation.blood.published import BLOOD, SANDBOX
from evaluation.cli.zstandard import FILES, corpora
from evaluation.tracked.run import signature

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
FLAGS = {"default": ["--io", "--workers", "--no-solver"],
         "opt": ["--io", "--workers", "--opt", "--no-solver"]}
TOOLS = (*FLAGS, "blood")
WARMUP, ROUNDS = 2, 30


def schedule(seed):
    rng = Random(seed)
    orders = {}
    for key in FILES:
        balanced = list(permutations(TOOLS)) * (ROUNDS//6)
        rng.shuffle(balanced)
        orders[key] = [rng.sample(TOOLS, 3) for _ in range(WARMUP)] + balanced
    for block in range(WARMUP+ROUNDS):
        for key in rng.sample(list(FILES), len(FILES)):
            yield key, list(orders[key][block])


def commands(key):
    files = [f"{i:02}.gz" for i in range(FILES[key])]
    common = ["-j1", "-F", "fn ", *files]
    return {**{name: ["/"+name, "-z", "-h", *common] for name in FLAGS},
            "blood": ["/blood", "-z", "--no-config", "--no-unicode", "-a", "--no-filename", *common]}


def prepare(work):
    inputs, expected, files = {}, {}, {}
    for key, parts in corpora():
        (work/key).mkdir()
        if len(parts) != FILES[key] or not all(p.endswith(b"\n") for p in parts):
            raise ValueError(key)
        for i, chunk in enumerate(parts):
            name = f"{key}/{i:02}.gz"
            files[name] = work/name
            files[name].write_bytes(gzip.compress(chunk, compresslevel=6, mtime=0))
        raw = b"".join(parts)
        inputs[key] = [len(raw), sha256(raw).hexdigest()]
        expected[key] = b"".join(row+b"\n" for row in raw.split(b"\n") if b"fn " in row)
    return inputs, expected, files


def trial(work, blood, seed):
    if signature(blood)[1] != BLOOD["bgrep"][1] or len(os.sched_getaffinity(0)) != 1:
        raise ValueError("use pinned bgrep and one CPU")
    source = ROOT/"utilities/lgrep.kn"
    timer = ROOT/"evaluation/distance/measure.c"
    tools = dict(blood=blood, meter=work/"meter")
    run(["cc", "-O2", timer, "-o", tools["meter"]], check=True)
    for name, flags in FLAGS.items():
        tools[name] = work/name
        run([ROOT/"kern", "build", source, *flags, "-o", tools[name]], check=True)
    box = ["bwrap", *SANDBOX]
    for name, tool in tools.items():
        box.extend(["--ro-bind", str(tool), "/"+name])
    inputs, expected, files = prepare(work)
    files.update(tools, source=source, timer=timer, compiler=ROOT/"kern")
    pins = {k: signature(v) for k, v in files.items()}
    trials = []
    for key, order in schedule(seed):
        prefix = [*box, "--ro-bind", str(work/key), "/data", "--chdir", "/data", "/meter"]
        row = [key, order]
        for name in order:
            proc = run([*prefix, *commands(key)[name]], stdin=DEVNULL, capture_output=True, timeout=15)
            if proc.returncode or proc.stdout != expected[key]:
                raise ValueError((key, name, proc.returncode, proc.stderr[:240]))
            wall, cpu, rss = proc.stderr.split()
            row.append([float(wall), float(cpu), int(rss)])
        trials.append(row)
    if pins != {k: signature(v) for k, v in files.items()}:
        raise ValueError("input changed")
    return dict(scored=False, cpu=next(iter(os.sched_getaffinity(0))), nice=os.nice(0),
                python=platform.python_version(), zlib=zlib.ZLIB_RUNTIME_VERSION,
                seed=seed, rounds=ROUNDS, warmup=WARMUP, flags=FLAGS, pins=pins,
                commands={k: commands(k) for k in FILES}, inputs=inputs,
                outputs={k: [len(v), sha256(v).hexdigest()] for k, v in expected.items()},
                columns=["wall_ms", "cpu_ms", "peak_kib"], trials=trials)


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--bgrep", type=Path, required=True)
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    with TemporaryDirectory(prefix="gzip-search-") as tmp:
        result = trial(Path(tmp), args.bgrep.resolve(), args.seed)
    with args.out.open("x") as stream:
        json.dump(result, stream, separators=(",", ":"))
        stream.write("\n")
