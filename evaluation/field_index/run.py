"""Compare bounded grouping with the preceding lfields and pinned Blood bawk."""
from argparse import ArgumentParser
from collections import defaultdict
from hashlib import sha256
from pathlib import Path
from random import Random
from statistics import median
from subprocess import run
from tempfile import TemporaryDirectory
import csv
import json
import os
import platform
import sys

from evaluation.blood.published import SANDBOX

ROOT = Path(__file__).resolve().parents[2]
HERE = ROOT/"evaluation/field_index"
BASE = "d41fe9b3d365cf9c4257fcaa3380b062a012ec73"
OLD = "8a1ca9b611cf510110f8f759ae272603881abf4f2b5f1614f9c4d76b4e7fa25b"
GROWING = "ce9b060538eb8c75b3e480bafa45032d305182c4"
GROWING_SOURCE = "c35252c7bd6f848273a74f67e72e7dd24e134e09f47481f2f7ee4529a46c2157"
BAWK = "35e31cca4edb795b48c98275f274681673013db97c426f2593e52c6bea98beeb"
FLAGS = ["--io", "--opt", "--no-solver"]
WARM, ROUNDS = 2, 30
JOBS = {
    "count": (["count", "1"], "{a[$1]++} END {for (k in a) print k,a[k]}"),
    "mean": (["mean", "1", "2"], "{a[$1]+=$2;n[$1]++} END {for (k in a) print k,a[k]/n[k]}"),
    "freq": (["freq"], "{for(i=1;i<=NF;i++) a[$i]++} END {for(k in a) print k,a[k]}"),
}
CASES = {f"{op}-{n}": (op, n) for op in JOBS for n in (128, 16384, 65536)}


def signature(data):
    return [len(data), sha256(data).hexdigest()]


def commands(op, n, compact=False):
    args, script = JOBS[op]
    tools = dict(metal=["/metal", *args], blood=["/blood", "-F", "\t", "-v", "OFS=\t", script])
    if compact or n <= 16384:
        tools["old"] = ["/old", *args]
    return tools


def fixture(op, n):
    # Four or more shuffled passes. Each key sees paired offsets of opposite sign.
    keys = [b"node-%06d" % i for i in range(n)]
    rng = Random(2467+n)
    order = list(range(n))
    passes = 262144//n
    data = bytearray()
    for step in range(passes):
        rng.shuffle(order)
        if step == 0:
            first = order.copy()
        if op == "freq":
            for j in range(0, n, 4):
                data.extend(b"\t".join(keys[i] for i in order[j:j+4])+b"\n")
        else:
            delta = (step//2+1) * (1 if step % 2 else -1)
            for i in order:
                data.extend(keys[i]+b"\t%d\n" % (i % 997 - 498 + delta))
    expected = b"".join(keys[i]+b"\t%d\n" % (i % 997 - 498 if op == "mean" else passes)
                        for i in first)
    return data, expected


def schedule(seed, compact=False):
    rng = Random(seed)
    plans = {}
    for key, case in CASES.items():
        names = list(commands(*case, compact=compact))
        size = len(names)
        plans[key] = [rng.sample(names, size) for _ in range(WARM)]
        for _ in range(ROUNDS//size):
            order = rng.sample(names, size)
            for j in rng.sample(range(size), size):
                plans[key].append(order[j:]+order[:j])
    for row in range(WARM+ROUNDS):
        for key in rng.sample(list(CASES), len(CASES)):
            yield key, plans[key][row]


def trial(work, seed, old, blood, pilot=False, compact=False):
    base, digest = (GROWING, GROWING_SOURCE) if compact else (BASE, OLD)
    if sha256(old.read_bytes()).hexdigest() != digest or sha256(blood.read_bytes()).hexdigest() != BAWK:
        raise ValueError("unexpected old source or bawk")
    cpu, = os.sched_getaffinity(0)
    tools = dict(meter=work/"meter", blood=blood.resolve())
    files = dict(compiler=ROOT/"kern", source=ROOT/"utilities/lfields.kn", previous=old,
                 timer=ROOT/"evaluation/distance/measure.c")
    run(["cc", "-O2", files["timer"], "-o", tools["meter"]], check=True)
    for name, source in [("metal", "source"), ("old", "previous")]:
        tools[name] = work/name
        run([files["compiler"], "build", files[source], *FLAGS, "-o", tools[name]], check=True)
    box = ["bwrap", *SANDBOX]
    for name, tool in tools.items():
        box.extend(["--ro-bind", str(tool), "/"+name])
    files.update(tools)
    expected, sorted_rows = {}, {}
    for key, case in CASES.items():
        data, expected[key] = fixture(*case)
        sorted_rows[key] = sorted(expected[key].splitlines(keepends=True))
        files[key] = work/key
        files[key].write_bytes(data)
    pins = {k: signature(p.read_bytes()) for k, p in files.items()}
    cmds = {k: commands(*case, compact=compact) for k, case in CASES.items()}
    trials = []
    for key, order in schedule(seed, compact):
        row = [key, order]
        for name in order:
            with files[key].open("rb") as stream:
                result = run([*box, "/meter", *cmds[key][name]], stdin=stream,
                             capture_output=True, timeout=15)
            valid = (sorted(result.stdout.splitlines(keepends=True)) == sorted_rows[key]
                     if name == "blood" else result.stdout == expected[key])
            if result.returncode or not valid:
                raise ValueError((key, name, result.returncode, result.stderr[:240], result.stdout[:50]))
            wall, cpu_ms, rss = result.stderr.split()
            row.append([float(wall), float(cpu_ms), int(rss)])
        trials.append(row)
        if pilot:
            print(row, flush=True)
            if len(trials) == len(CASES):
                break
    if pins != {k: signature(p.read_bytes()) for k, p in files.items()}:
        raise ValueError("files changed")
    return dict(scored=False, base=base, cpu=cpu, nice=os.nice(0), python=platform.python_version(),
                seed=seed, rounds=ROUNDS, warmup=WARM, flags=FLAGS, pins=pins, commands=cmds,
                outputs={k: signature(v) for k, v in expected.items()},
                columns=["wall_ms", "cpu_ms", "peak_kib"], trials=trials)


def rows(session):
    groups = defaultdict(list)
    for key, order, *samples in session["trials"][WARM*len(CASES):]:
        groups[key].append(dict(zip(order, samples, strict=True)))
    for key in CASES:
        for i, metric in enumerate(session["columns"]):
            metal = [r["metal"][i] for r in groups[key]]
            for peer in session["commands"][key]:
                if peer == "metal":
                    continue
                other = [r[peer][i] for r in groups[key]]
                ratios = sorted(x/y for x, y in zip(metal, other, strict=True))
                yield (session["seed"], key, metric, peer, median(metal), median(other),
                       sum(r < 1 for r in ratios), median(ratios), ratios[4], ratios[-5])


def report(out, compact=False):
    prefix = "compact" if compact else "run"
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(["seed", "case", "metric", "peer", "metal_median", "peer_median",
                     "metal_lower", "paired_median_ratio", "low", "high"])
    for i in (1, 2):
        writer.writerows(rows(json.loads((HERE/f"{prefix}{i}.json").read_text())))


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--compact", action="store_true", help="compare with the growing index")
    parser.add_argument("--seed", type=int)
    parser.add_argument("--old", type=Path)
    parser.add_argument("--bawk", type=Path, default=ROOT/".research/blood/bawk-files/bawk")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if args.output is None and args.old is None and args.seed is None:
        report(sys.stdout, args.compact)
    elif args.output is None or args.old is None or args.seed is None:
        parser.error("fresh timings require --output, --old and --seed together")
    else:
        with TemporaryDirectory() as directory:
            session = trial(Path(directory), args.seed, args.old, args.bawk, compact=args.compact)
        with args.output.open("x") as out:
            json.dump(session, out, separators=(",", ":"))
            out.write("\n")
