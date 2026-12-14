"""Compare strided map queries with the scalar task and the public CPU peers."""
import argparse
from functools import cache
import json
import os
from pathlib import Path
import random
from struct import pack
import subprocess

from . import ROOT, answer, canonical, digest
from . import compare, images, map_workloads, measure
from .candidate import MARKERS, PROJECT
from .generate import vector
from ..contract import require
from ..observe import Capture, write_report
from ..observe.report import audit
from ..stats.timings import ratios

BASE = "55f8f6fd4501dcd2dc38050b943c663b4271dea86f3bd3e2c0b87cf32ddf5d68"
PROGRAMS = ("Bulk", "Kern", "Clang", "GCC", "Rust")
BLOCKS, WARMUPS = 63, 3
ROWS = 65536


def source():
    original = images.SOURCES["Kern"].read_bytes()
    require(digest(original) == BASE, "changed scalar task")
    text = original.decode()
    start = text.index("  proc lookup(")
    stop = text.index("  proc request(", start)
    return text[:start] + (ROOT/"bulk.kn").read_text() + "\n" + text[stop:]


def build(folder):
    folder.mkdir(parents=True)
    src = folder/"bulk.kn"
    src.write_text(source())
    binaries = {}
    compiler = PROJECT/"kern-cross"
    for mode in images.MODES:
        files = binaries[mode] = {k: images.build(folder, mode, k) for k in PROGRAMS[1:]}
        dest = folder/mode/"Bulk"
        dest.mkdir()
        code = dest/"kernels.kn"
        code.write_text(images.source_text(src, mode))
        files["Bulk"] = dest/"program"
        subprocess.run([compiler, "build", code, *images.KERN, "-o", files["Bulk"]], check=True, timeout=30)
        subprocess.run([compiler, "audit", files["Bulk"]], capture_output=True, check=True, timeout=30)
    return binaries


def sparse(label, count, step, zero=False, unaligned=False):
    # Two historical stress inputs queried only zero and stored only zeros.
    # Vary both values and keys separately, retaining the exact old packets.
    rng = random.Random(43218)
    keys = [(i*step + (0 if zero else 3)) % 2**32 for i in range(count)]
    if step > 1 and not unaligned:
        keys[-1] = 0
    data = bytearray(b"pad" if unaligned else b"")
    offset = len(data)
    records = {}
    queries = []
    for i in range(ROWS - int(unaligned)):
        k = keys[i % count]
        v = a = b = 0
        if not zero:
            v = rng.getrandbits(32)
            a = rng.choice(keys)
            b = rng.choice(keys) if rng.randrange(3)==0 else rng.getrandbits(32)
        data.extend(pack("<IIII", k, v, a, b))
        queries.extend((a, b))
        records[k] = v
    item = vector(label, "hash_map_lookup", data, offset=offset)
    expected = b"\0" + b"".join(pack("<BI", k in records, records.get(k, 0)) for k in queries)
    require(expected == answer(item.operation, item.packet), "map oracle disagreement")
    return item, expected


@cache
def requests():
    tasks = {"base": compare.requests()[2]["BS-MICRO-0024/base"]}
    tasks.update({k: map_workloads.request(k)[:2] for k in map_workloads.CASES})
    for label, count in (("zero1", 1), ("zero32", 32)):
        tasks[label] = sparse(label, count, 1, zero=True)
    for label, count in (("one", 1), ("small", 32), ("hot", 4096)):
        tasks[label] = sparse(label, count, 1)
    tasks["chain"] = sparse("chain", 32, 2*ROWS)
    tasks["unaligned"] = sparse("unaligned", 17, 2*ROWS, unaligned=True)
    return tasks


def schedule(seed):
    rng = random.Random(seed)
    cases = [(m, k) for m in images.MODES for k in requests()]
    for block in range(-WARMUPS, BLOCKS):
        for mode, key in rng.sample(cases, len(cases)):
            yield block, mode, key, rng.sample(PROGRAMS, len(PROGRAMS))


def plan(seed):
    scripts = ("bulk.py", "bulk.kn", "map_workloads.py", "generate.py", "oracle.py",
               "candidate.py", "../observe/__init__.py", "../observe/report.py", "../stats/timings.py")
    cpu = compare.plan(fresh=True)
    basis = {key: cpu[key] for key in ("flags", "inputs", "scripts", "recipes", "probes")}
    return dict(**MARKERS, seed=seed, blocks=BLOCKS, warmups=WARMUPS, programs=list(PROGRAMS),
                cpu_suite=basis, candidate=digest(source().encode()),
                scripts={s: digest((ROOT/s).read_bytes()) for s in scripts},
                packets={k: [digest(i.packet), digest(out)] for k, (i, out) in requests().items()})


def identity(folder):
    require((folder/"bulk.kn").read_text()==source(), "changed candidate")
    result = {}
    for mode in images.MODES:
        row = result[mode] = {}
        for name in PROGRAMS:
            src = folder/"bulk.kn" if name=="Bulk" else images.SOURCES[name]
            dest = folder/mode/name
            code = (dest/("kernels.kn" if name=="Bulk" else src.name)).read_text()
            require(code == images.source_text(src, mode), "changed built source")
            if name=="Rust":
                require(code==(dest/"src/bin/micro.rs").read_text(), "changed cargo input")
            binary = (dest/"program").read_bytes()
            row[name] = dict(source=digest(code.encode()), sha256=digest(binary), bytes=len(binary))
    return result


def check(binaries=None):
    results = {}
    for mode in images.MODES:
        prepared = mode=="prepared"
        for key, (item, out) in compare.requests()[2].items():
            if prepared and out[0]:
                continue
            for name in PROGRAMS:
                results[f"{mode}/{key}/{name}"] = digest(out) if binaries is None else measure.trial(
                    binaries[mode][name], item, out, prepared)["output"]
    return digest(canonical(results))


def collect(folder, cpu, seed):
    require(cpu in os.sched_getaffinity(0), "CPU outside affinity")
    tools = images.tool_info()
    spec = plan(seed)
    binaries = build(folder)
    builds = identity(folder)
    checked = check(binaries)
    require(checked==check(), "preflight failed")
    print("CPU fixture and boundary checks passed", flush=True)
    with Capture(folder/"host.json", exclude=[cpu]) as capture:
        os.sched_setaffinity(0, {cpu})
        capture.metadata.update(plan=spec, tools=tools, host=compare.host(), images=builds, preflight=checked)
        for block, mode, key, order in schedule(seed):
            for name in order:
                with capture.trial(mode+"/"+key, name, block) as row:
                    row.update(measure.trial(binaries[mode][name], *requests()[key], mode=="prepared"))
        require(compare.host()==capture.metadata["host"] and tools==images.tool_info()
                and spec==plan(seed) and builds==identity(folder), "inputs changed during measurement")


def pairs(record):
    trials = iter(record["trials"])
    spec = record["metadata"]["plan"]
    seed = spec["seed"]
    cells = {}
    for block, mode, key, order in schedule(seed):
        group = mode+"/"+key
        values = {}
        wanted = spec["packets"][key][1]
        for name in order:
            row = next(trials, None)
            require(row and row["completed"] is True and type(row["block"]) is int
                    and (row["group"], row["case"], row["block"]) ==
                    (group, name, block), "incomplete or reordered comparison")
            values[name] = compare.duration(dict(row, name=name), name, mode, wanted)
        if block >= 0:
            for peer in PROGRAMS[1:]:
                first = "candidate" if order.index("Bulk") < order.index(peer) else "baseline"
                cells.setdefault(group+"/"+peer, []).append(dict(block=str(block), first=first,
                    candidate=values["Bulk"], baseline=values[peer], candidate_ok=True, baseline_ok=True))
    require(next(trials, None) is None, "extra observation")
    return cells


def summarize(folder):
    record = audit(folder/"host.json")
    meta = record["metadata"]
    host = meta["host"]
    require(record["window"]["completed"] and host["machine"]=="x86_64" and host["os"]=="Linux"
            and len(host["affinity"])==1 and host["affinity"]==record["observer"]["target_cpus"],
            "wrong platform or incomplete collection")
    require(meta["plan"]==plan(meta["plan"]["seed"]) and meta["images"]==identity(folder)
            and meta["preflight"]==check(), "changed inputs or checks")
    expected = [f"{m}/{k}/{p}" for m in images.MODES for k in requests() for p in PROGRAMS[1:]]
    return dict(**MARKERS, host_sha256=digest((folder/"host.json").read_bytes()),
                risks=record["risks"], gaps=record["gaps"], **ratios(pairs(record), expected, core=False))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--out", type=Path)
    action.add_argument("--replay", type=Path)
    parser.add_argument("--cpu", type=int)
    parser.add_argument("--seed", type=int, default=20261214)
    args = parser.parse_args()
    if args.out:
        if args.cpu is None:
            parser.error("collection requires --cpu")
        collect(args.out, args.cpu, args.seed)
    folder = args.out or args.replay
    report = summarize(folder)
    path = folder/"intervals.json"
    if args.out:
        write_report(path, report)
    else:
        require(report==json.loads(path.read_bytes()), "changed intervals")
    print(f"{report['family_size']} paired comparisons, unscored. See {path}")


if __name__=="__main__":
    main()
