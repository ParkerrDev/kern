"""Warm local index scans. Use an isolated directory on disk for TMPDIR."""
from argparse import ArgumentParser
from hashlib import sha256
from itertools import permutations, product
import json
import os
from pathlib import Path
from random import Random
from shutil import which
from subprocess import DEVNULL, run
from tempfile import TemporaryDirectory

from evaluation.blood.published import SANDBOX

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
BFD = "0ee3bdedaef794642d69afd244cf4ba4f55e15acea6372eda062b005024899ac"
FLAGS = ["--io", "--workers", "--opt", "--no-solver"]
CASES = list(product((1024, 65536), (2, 4), ("all", "suffix")))
NAMES = ("metal", "blood", "git")
WARMUP = 2
ROUNDS = 30


def commands(query, bare=False):
    match = query == "suffix"
    return {
        "metal": ["/metal", "--tracked", *([] if bare else ["."]), *(["-name", "*.kn"] if match else []), "-print0"],
        "blood": ["/blood", "--tracked", "-H", "-j", "1", "-0",
                  *(["-e", "kn"] if match else []),
                  *(["--strip-cwd-prefix=always", ""] if bare else ["", "."])],
        "git": ["/git", "ls-files", "-z", *([] if bare else ["--format=./%(path)"]), "--", *(["*.kn"] if match else [])],
    }


def schedule(seed):
    rng = Random(seed)
    orders = {}
    for case in CASES:
        balanced = list(permutations(NAMES))*(ROUNDS//6)
        rng.shuffle(balanced)
        orders[case] = [rng.sample(NAMES, 3) for _ in range(WARMUP)] + balanced
    for block in range(WARMUP+ROUNDS):
        for case in rng.sample(CASES, len(CASES)):
            yield case, list(orders[case][block])


def paths(count):
    return [f"pkg/{i//256:04}/src/File{i:05}.{'kn' if i%5 == 0 else 'txt'}".encode() for i in range(count)]


def output(names, query, bare=False):
    return b"".join((b"" if bare else b"./")+p+b"\0" for p in names if query == "all" or p.endswith(b".kn"))


def prepare(folder, count, version):
    folder.mkdir()
    def git(*args, data=b""):
        env = dict(PATH=os.defpath, LC_ALL="C", GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull)
        return run(["git", *args], cwd=folder, env=env, input=data, capture_output=True,
                   timeout=30, check=True).stdout

    git("init", "-q", "--object-format=sha1", "-b", "master")
    oid = git("hash-object", "-w", "--stdin", data=b"x").strip()
    rows = b"".join(b"100644 "+oid+b"\t"+name+b"\n" for name in paths(count))
    git("update-index", "--index-info", data=rows)
    git("update-index", "--index-version="+str(version))
    index = folder/".git/index"
    raw = index.read_bytes()
    if raw[:12] != b"DIRC"+version.to_bytes(4, "big")+count.to_bytes(4, "big"):
        raise ValueError("unexpected index")
    return index


def signature(path):
    raw = path.read_bytes()
    return [len(raw), sha256(raw).hexdigest()]


def trial(work, bfd, seed, bare):
    if signature(bfd)[1] != BFD:
        raise ValueError("expected pinned bfd 0.1.2")
    if len(os.sched_getaffinity(0)) != 1:
        raise ValueError("select one free CPU with taskset")
    tools = dict(metal=work/"metal", blood=bfd, git=Path(which("git")), meter=work/"meter")
    source = ROOT/"utilities/lfind.kn"
    timer = ROOT/"evaluation/distance/measure.c"
    run([ROOT/"kern", "build", source, *FLAGS, "-o", tools["metal"]], check=True)
    run(["cc", "-O2", timer, "-o", tools["meter"]], check=True)
    box = ["bwrap", *SANDBOX, "--setenv", "HOME", "/", "--setenv", "PATH", "/usr/bin"]
    for key, tool in tools.items():
        box.extend(["--ro-bind", str(tool), "/"+key])
    fixtures = {}
    jobs = {}
    for count, version, query in CASES:
        key = f"{count}-v{version}"
        if key not in fixtures:
            fixtures[key] = prepare(work/key, count, version)
        jobs[key+"-"+query] = output(paths(count), query, bare)
    files = {**tools, "source": source, "timer": timer, "compiler": ROOT/"kern", **fixtures}
    pins = {k: signature(path) for k, path in files.items()}
    trials = []
    for (count, version, query), order in schedule(seed):
        key = f"{count}-v{version}"
        prefix = [*box, "--ro-bind", str(work/key), "/index", "--chdir", "/index", "/meter"]
        label = key+"-"+query
        row = [label, order]
        for name in order:
            proc = run([*prefix, *commands(query, bare)[name]], stdin=DEVNULL, capture_output=True, timeout=15)
            if proc.returncode or proc.stdout != jobs[label]:
                raise ValueError((label, name, proc.returncode, proc.stderr[:240], proc.stdout[:80]))
            wall, cpu, rss = proc.stderr.split()
            row.append([float(wall), float(cpu), int(rss)])
        trials.append(row)
    if pins != {k: signature(path) for k, path in files.items()}:
        raise ValueError("inputs changed during measurement")
    return dict(scored=False, cpu=next(iter(os.sched_getaffinity(0))), nice=os.nice(0),
                seed=seed, rounds=ROUNDS, warmup=WARMUP, pins=pins, flags=FLAGS,
                git=run(["git", "--version"], capture_output=True, check=True).stdout.decode().strip(),
                commands={q: commands(q, bare) for q in ("all", "suffix")},
                outputs={k: [len(v), sha256(v).hexdigest()] for k, v in jobs.items()},
                columns=["wall_ms", "cpu_ms", "peak_kib"], trials=trials)


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--bfd", type=Path, required=True)
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--bare", action="store_true")
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    with TemporaryDirectory(prefix="index-study-") as tmp:
        report = trial(Path(tmp), args.bfd.resolve(), args.seed, args.bare)
    with args.out.open("x") as stream:
        json.dump(report, stream, separators=(",", ":"))
        stream.write("\n")
