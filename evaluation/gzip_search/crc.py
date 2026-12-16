"""Rebuild both lgrep revisions, then interleave them with pinned bgrep."""
from argparse import ArgumentParser
from collections import defaultdict
import csv
from hashlib import sha256
import json
import os
from pathlib import Path
import platform
from random import Random
from statistics import median
from subprocess import DEVNULL, run
import sys
from tempfile import TemporaryDirectory
import zlib

from evaluation.gzip_search.run import (BLOOD, FILES, FLAGS, HERE, ROOT, ROUNDS, SANDBOX,
                                        TOOLS, WARMUP, commands, prepare, signature)

BASE = "5197164549c3cca31bbb14a01600968ad44dc3b0"
NAMES = (*TOOLS, "old-default", "old-opt")
STUDIES = {
    "crc": (BASE, "run1.json"),
    "deflate": ("98b6499176bbe4d60a6384a64470a51ca9c8f382", "crc1.json"),
}


def schedule(seed):
    rng = Random(seed)
    orders = {}
    for key in FILES:
        # In every group of five, every tool occupies every position once.
        orders[key] = [rng.sample(NAMES, 5) for _ in range(WARMUP)]
        for _ in range(ROUNDS//5):
            order = rng.sample(NAMES, 5)
            for i in rng.sample(range(5), 5):
                orders[key].append(order[i:]+order[:i])
    for block in range(WARMUP+ROUNDS):
        for key in rng.sample(list(FILES), len(FILES)):
            yield key, orders[key][block]


def jobs(key):
    cmds = commands(key)
    for name in FLAGS:
        cmds["old-"+name] = ["/old-"+name, *cmds[name][1:]]
    return cmds


def trial(work, blood, old, seed, study="crc"):
    base, reference = STUDIES[study]
    if signature(blood)[1] != BLOOD["bgrep"][1] or len(os.sched_getaffinity(0)) != 1:
        raise ValueError("use pinned bgrep and one CPU")
    if sha256(old.read_bytes()).hexdigest() != json.loads((HERE/reference).read_text())["pins"]["source"][1]:
        raise ValueError("unexpected previous lgrep source")
    timer = ROOT/"evaluation/distance/measure.c"
    inputs, expected, files = prepare(work)
    tools = dict(blood=blood, meter=work/"meter")
    run(["cc", "-O2", timer, "-o", tools["meter"]], check=True)
    for prefix, source in [("", ROOT/"utilities/lgrep.kn"), ("old-", old)]:
        files[prefix+"source"] = source
        for name, flags in FLAGS.items():
            exe = work/(prefix+name)
            run([ROOT/"kern", "build", source, *flags, "-o", exe], check=True)
            tools[prefix+name] = exe
    box = ["bwrap", *SANDBOX]
    for key, tool in tools.items():
        box.extend(["--ro-bind", str(tool), "/"+key])
    files.update(tools, timer=timer, compiler=ROOT/"kern")
    pins = {k: signature(v) for k, v in files.items()}
    trials = []
    for key, order in schedule(seed):
        prefix = [*box, "--ro-bind", str(work/key), "/data", "--chdir", "/data", "/meter"]
        row = [key, order]
        for name in order:
            proc = run([*prefix, *jobs(key)[name]], stdin=DEVNULL, capture_output=True, timeout=15)
            if proc.returncode or proc.stdout != expected[key]:
                raise ValueError((key, name, proc.returncode, proc.stderr[:240]))
            wall, cpu, rss = proc.stderr.split()
            row.append([float(wall), float(cpu), int(rss)])
        trials.append(row)
    if pins != {k: signature(v) for k, v in files.items()}:
        raise ValueError("input changed")
    return dict(scored=False, base=base, cpu=next(iter(os.sched_getaffinity(0))), nice=os.nice(0),
                python=platform.python_version(), zlib=zlib.ZLIB_RUNTIME_VERSION,
                seed=seed, rounds=ROUNDS, warmup=WARMUP, flags=FLAGS, pins=pins,
                commands={k: jobs(k) for k in FILES}, inputs=inputs,
                outputs={k: [len(v), sha256(v).hexdigest()] for k, v in expected.items()},
                columns=["wall_ms", "cpu_ms", "peak_kib"], trials=trials)


def rows(data):
    groups = defaultdict(list)
    for key, order, *sample in data["trials"][WARMUP*len(FILES):]:
        groups[key].append(dict(zip(order, sample, strict=True)))
    for key in FILES:
        for i, metric in enumerate(data["columns"]):
            for build in FLAGS:
                current = [r[build][i] for r in groups[key]]
                for peer in ("blood", "old-"+build):
                    control = [r[peer][i] for r in groups[key]]
                    ratios = sorted(m/b for m, b in zip(current, control, strict=True))
                    yield (key, metric, build, peer, median(current), median(control),
                           sum(x < 1 for x in ratios), median(ratios), ratios[4], ratios[-5])


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--study", choices=STUDIES, default="crc")
    parser.add_argument("--bgrep", type=Path)
    parser.add_argument("--old", type=Path)
    parser.add_argument("--seed", type=int)
    parser.add_argument("out", nargs="?", type=Path)
    args = parser.parse_args()
    if args.out:
        if not args.bgrep or not args.old or args.seed is None:
            parser.error("supply --bgrep, --old and --seed")
        with TemporaryDirectory(prefix="gzip-crc-") as tmp:
            data = trial(Path(tmp), args.bgrep.resolve(), args.old.resolve(), args.seed, args.study)
        with args.out.open("x") as stream:
            json.dump(data, stream, separators=(",", ":"))
            stream.write("\n")
    else:
        writer = csv.writer(sys.stdout, lineterminator="\n")
        writer.writerow(["session", "case", "metric", "build", "peer", "metal", "control",
                         "metal_lower_pairs", "median_paired_ratio", "lower", "upper"])
        for j in (1, 2):
            for row in rows(json.loads((HERE/f"{args.study}{j}.json").read_text())):
                writer.writerow([j, *(round(x, 6) if isinstance(x, float) else x for x in row)])
