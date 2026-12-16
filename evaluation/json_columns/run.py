"""Compare scalar JSON projections and two existing commands with Blood bjq."""
import argparse
import csv
from hashlib import sha256
import json
import os
from pathlib import Path
import platform
from random import Random
from statistics import median
from subprocess import run
import sys
from tempfile import TemporaryDirectory

from evaluation.blood.published import SANDBOX

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
BASE = "c33ff59acdd49f50bd3da361b7ab66161da7f447"
COLUMNS = "8aa73976e6456a1bf70e0b3c1465568243665771"
COLUMNS_SHA = "87eabafed40186c15c78d9bc00e9b3c7533097df5ad400fa06509a5df453f7f1"
OLD = "fe9c2b592d05dd6f3763dd54be4376744c643e7f28a849287c1003612c4b2ce9"
BJQ = "c279b1f2eb2fafff4c01835baa740ce9acfe88e539b4b8082105b6d6f5ad70a2"
FLAGS = ["--io", "--opt", "--no-solver"]
WARM, ROUNDS = 2, 30
PATHS = {
    "access": ["user.id", "path", "status", "ms"],
    "sensor": ["seq", "min", "max", "ok", "extra"],
    "escaped": ["id", "name", "detail"],
    "sparse": ["meta.zone", "key", "meta.value", "a", "b", "c", "d", "e"],
}
JOBS = {name+"-"+mode: (name, mode) for name in PATHS for mode in ("csv", "tsv")}
JOBS.update(raw=("escaped", "raw"), count=("access", "count"))


def commands(key):
    name, mode = JOBS[key]
    if mode in ("csv", "tsv"):
        fields = PATHS[name]
        query = "[" + ",".join("."+field for field in fields) + "] | @" + mode
        return dict(metal=["/metal", mode, *fields], blood=["/blood", "-r", query])
    args, query = (["raw", "name"], ["-r", ".name"]) if mode == "raw" else (["count"], ["-s", "length"])
    return dict(metal=["/metal", *args], blood=["/blood", *query], previous=["/previous", *args])


def record(name, i):
    if name == "access":
        return dict(user=dict(id=i % 953, country="uk"), status=200+i % 5*100,
                    path=f"/api/group/{i%103}/data", ms=i % 657, unused=[None, True, i])
    if name == "sensor":
        return dict(seq=i, min=-(i % 499)-1, max=i*11+7, ok=i % 7 != 0, extra=None)
    if name == "escaped":
        names = ['"青", north', 'a\tb\r\nc', 'back\\slash', '🎼', 'line\nbreak', 't\\r\\n']
        return dict(id=i, name=names[i % len(names)], detail='α, "β"\r\n'+str(i)+'\t\\')
    if name == "sparse":
        row = dict(key="k"+str(i % 461), a=i, e="", c=None)
        if i % 3:
            row["meta"] = dict(zone="z"+str(i % 10), value=i % 2 == 0)
        if i % 5:
            row["d"] = "ready"
        return row
    raise ValueError(name)


def fixture(name):
    data = bytearray()
    for i in range(32768):
        item = record(name, i)
        data += json.dumps(item, ensure_ascii=i % 2 == 0, separators=(",", ":")).encode()+b"\n"
    return data


def signature(data):
    return [len(data), sha256(data).hexdigest()]


def schedule(seed, calls=None):
    if calls is None:
        calls = {k: commands(k) for k in JOBS}
    rng = Random(seed)
    plans = {}
    for key in calls:
        names = list(calls[key])
        size = len(names)
        if ROUNDS % size:
            raise ValueError("unbalanced number of launches")
        plans[key] = [rng.sample(names, size) for _ in range(WARM)]
        for _ in range(ROUNDS//size):
            order = rng.sample(names, size)
            for offset in rng.sample(range(size), size):
                plans[key].append(order[offset:]+order[:offset])
    for i in range(WARM+ROUNDS):
        for key in rng.sample(list(calls), len(calls)):
            yield key, plans[key][i]


def restore(source, revision, digest):
    data = run(["git", "show", revision+":utilities/ljson.kn"], cwd=ROOT,
               check=True, capture_output=True).stdout
    if signature(data)[1] != digest:
        raise ValueError(f"unexpected ljson source at {revision}")
    source.write_bytes(data)


def prepare(work, blood, first, compiler):
    files = dict(compiler=compiler, source=work/"columns.kn",
                 timer=ROOT/"evaluation/distance/measure.c", old=work/"previous.kn")
    restore(files["source"], COLUMNS, COLUMNS_SHA)
    if first:
        restored = work/"first.kn"
        run(["patch", "--batch", "-o", restored, files["source"], HERE/"first.patch"], check=True)
        files["source"] = restored
    restore(files["old"], BASE, OLD)
    return build(work, blood, files, PATHS, fixture)


def build(work, blood, files, inputs, generate):
    if signature(blood.read_bytes())[1] != BJQ:
        raise ValueError("unexpected bjq")
    tools = dict(meter=work/"meter", metal=work/"metal", previous=work/"previous", blood=blood)
    run(["cc", "-O2", files["timer"], "-o", tools["meter"]], check=True)
    for tool, src in (("metal", "source"), ("previous", "old")):
        run([files["compiler"], "build", files[src], *FLAGS, "-o", tools[tool]], check=True)
    for name in inputs:
        files[name] = work/name
        files[name].write_bytes(generate(name))
    box = ["bwrap", *SANDBOX]
    for tool, exe in tools.items():
        box.extend(["--ro-bind", str(exe), "/"+tool])
    files.update(tools)
    return files, box


def oracle(path, command):
    with path.open("rb") as stream:
        return run(["jq", *command[1:]], stdin=stream, check=True,
                   capture_output=True, timeout=30).stdout


def trial(work, blood, seed, first, compiler):
    files, box = prepare(work, blood, first, compiler)
    calls = {k: commands(k) for k in JOBS}
    archive = HERE/("first1.json" if first else "run1.json")
    return measure(files, box, seed, BASE, JOBS, calls, archive)


def measure(files, box, seed, base, jobs, calls, archive):
    cpu, = os.sched_getaffinity(0)
    pins = {k: signature(p.read_bytes()) for k, p in files.items()}
    expected = {k: oracle(files[jobs[k][0]], calls[k]["blood"]) for k in jobs}
    trials = []
    for key, order in schedule(seed, calls):
        row = [key, order]
        for name in order:
            with files[jobs[key][0]].open("rb") as stream:
                result = run([*box, "/meter", *calls[key][name]], stdin=stream,
                             capture_output=True, timeout=20)
            if result.returncode or result.stdout != expected[key]:
                raise ValueError((key, name, result.returncode, result.stderr[:160],
                                  result.stdout[:80], expected[key][:80]))
            wall, cpu_ms, rss = result.stderr.split()
            row.append([float(wall), float(cpu_ms), int(rss)])
        trials.append(row)
        if seed is None and len(trials) == len(jobs):
            saved = json.loads(archive.read_text())
            if saved["commands"] != calls or saved["base"] != base:
                raise ValueError("commands or compiler revision differ from archive")
            if pins.keys() != saved["pins"].keys():
                raise ValueError("replay file set differs from archive")
            for key in pins.keys() - {"meter"}:
                if pins[key] != saved["pins"][key]:
                    raise ValueError(("replay mismatch", key, pins[key]))
            if {k: signature(v) for k, v in expected.items()} != saved["outputs"]:
                raise ValueError("output digests differ from archive")
            print("all commands matched jq and archived digests", pins["metal"], pins["previous"])
            return None
    if pins != {k: signature(p.read_bytes()) for k, p in files.items()}:
        raise ValueError("files changed")
    return dict(scored=False, base=base, cpu=cpu, nice=os.nice(0), python=platform.python_version(),
                jq=run(["jq", "--version"], capture_output=True, text=True, check=True).stdout.strip(),
                seed=seed, rounds=ROUNDS, warmup=WARM, flags=FLAGS, pins=pins, commands=calls,
                outputs={k: signature(v) for k, v in expected.items()},
                columns=["wall_ms", "cpu_ms", "peak_kib"], trials=trials)


def rows(session):
    groups = {k: [] for k in session["commands"]}
    for key, order, *samples in session["trials"][WARM*len(groups):]:
        groups[key].append(dict(zip(order, samples, strict=True)))
    for key in groups:
        for i, metric in enumerate(session["columns"]):
            metal = [r["metal"][i] for r in groups[key]]
            for peer in session["commands"][key]:
                if peer == "metal":
                    continue
                other = [r[peer][i] for r in groups[key]]
                ratios = sorted(x/y for x, y in zip(metal, other, strict=True))
                yield (session["seed"], key, metric, peer, median(metal), median(other),
                       sum(r < 1 for r in ratios), median(ratios), ratios[4], ratios[-5])


def report(out, first=False):
    prefix = "first" if first else "run"
    write_report(out, prefix)


def write_report(out, prefix):
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(["seed", "case", "metric", "peer", "metal_median", "peer_median",
                     "metal_lower", "paired_median_ratio", "low", "high"])
    for i in (1, 2):
        writer.writerows(rows(json.loads((HERE/f"{prefix}{i}.json").read_text())))


def main(description, runner, series=None):
    parser = argparse.ArgumentParser(description=description)
    if series:
        parser.add_argument("--source", type=Path)
    else:
        parser.add_argument("--first", action="store_true", help="replay the first version")
    parser.add_argument("--seed", type=int)
    parser.add_argument("--compiler", type=Path, default=ROOT/"kern")
    parser.add_argument("--bjq", type=Path, default=ROOT/".research/blood/bjq-files/bjq")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if args.output is None and args.seed is None and not args.check:
        if series:
            write_report(sys.stdout, series)
        else:
            report(sys.stdout, args.first)
    elif args.check != (args.output is None) or args.check != (args.seed is None):
        parser.error("choose --check or supply both --seed and --output")
    else:
        with TemporaryDirectory() as directory:
            option = args.first if not series else args.source
            if series and option is not None:
                option = option.resolve()
            result = runner(Path(directory), args.bjq.resolve(), args.seed, option, args.compiler.resolve())
        if args.output:
            with args.output.open("x") as output:
                json.dump(result, output, separators=(",", ":"))
                output.write("\n")


if __name__ == "__main__":
    main(__doc__, trial)
