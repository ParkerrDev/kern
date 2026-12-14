"""Check two saved copy batches for sensitivity to adapter placement."""
import argparse
from collections import Counter
import json
import os
from pathlib import Path
import random
import shutil
import subprocess

from . import ROOT, compare, copy_batch as batch, copy_intervals as intervals, digest
from ..contract import require
from ..observe import Capture, write_report
from ..observe.report import audit

SLOTS = {"original": (0, 1, 2), "swapped": (1, 0, 2), "identical": (0, 1, 2)}
DELTA = {"original": 0, "swapped": 121742, "identical": 231713}
SYMBOLS = ("current_copy", "previous_copy", "checked_move", "data",
           "current_copy_hint", "previous_copy_hint")


def addresses(folder):
    symbols = subprocess.check_output(["nm", "-n", folder/"batch"], text=True, timeout=15)
    items = [line.split() for line in symbols.splitlines()]
    result = {}
    for key in SYMBOLS:
        hits = [int(row[0], 16) for row in items if len(row)==3 and row[2]==key]
        require(len(hits)==1, "missing or repeated batch symbol")
        result[key] = hits[0]
    return result


def checked_capture(folder, cpu):
    record = audit(folder/"host.json")
    raw = (folder/"samples.txt").read_bytes()
    meta = record["metadata"]
    require(record["window"]["completed"] and len(record["trials"])==1
            and record["trials"][0]["completed"], "incomplete batch")
    require(record["observer"]["target_cpus"]==[cpu]==meta["host"]["affinity"]
            and meta["host"]["machine"]=="x86_64" and meta["host"]["os"]=="Linux",
            "wrong CPU or platform")
    require(meta["samples"]==digest(raw), "changed sample file")
    return record, raw


def inputs(folder, cpu):
    record, raw = checked_capture(folder, cpu)
    meta = record["metadata"]
    p = meta["plan"]
    require(p==batch.plan(p["seed"], p["control"], p["family"], p["offset"])
            and meta["images"]==batch.identity(folder), "changed original batch")
    current = (folder/"current_copy.bin").read_bytes()
    previous = (folder/"previous_copy.bin").read_bytes()
    prior_image = (folder/"previous/process/Kern/program").read_bytes()
    if p["control"]=="edges":
        pins = json.loads((ROOT/"history/edges-images.json").read_bytes())
        require(digest(prior_image)==pins["images"]["process"]["Kern"]["sha256"], "wrong archive")
    else:
        require(batch.retained_name(prior_image, previous)==p["control"], "wrong prior program")
    require(prior_image.count(previous)==1 and current!=previous
            and (folder/"process/Kern/program").read_bytes().count(current)==1, "wrong helper")
    slots = addresses(folder)
    validate(folder, (current, previous), slots, p["offset"])
    batch.pairs(p["seed"], raw.splitlines(), p["family"])
    return dict(plan=p, images=meta["images"], tools=meta["tools"], slots=slots, host=meta["host"],
                capture=digest((folder/"host.json").read_bytes()))


def validate(folder, codes, slots, offset):
    require(addresses(folder)==slots, "placement changed")
    first, second = (slots[k] for k in SYMBOLS[:2])
    require(first<second and first%64==second%64==offset, "wrong adapter entries")
    binary = (folder/"batch").read_bytes()
    a, b = codes
    # The two adapters have identical instruction lengths. Check their
    # payloads in order and at the expected separation, including A/A.
    start = binary.find(a)
    require(start>=0 and binary.count(a)==binary.count(b)==(2 if a==b else 1)
            and binary.startswith(b, start+second-first), "wrong adapter payloads")


def paired_inputs(sources):
    a, b = sources
    for field in ("control", "family"):
        require(a["plan"][field]==b["plan"][field], "different copy grids or controls")
    for field in ("offset", "seed"):
        require(a["plan"][field]!=b["plan"][field], "repeat needs distinct seeds and offsets")
    seeds = [s["plan"]["seed"]+delta for s in sources for delta in DELTA.values()]
    require(len(set(seeds))==len(seeds), "overlapping schedules")
    for key in ("current_copy.bin", "previous_copy.bin", "process/Kern/program",
                "previous/process/Kern/program"):
        require(a["images"][key]==b["images"][key], "different programs")
    require(a["tools"]==b["tools"], "different toolchains")
    require(a["host"]==b["host"], "different hosts")


def setup(folder, source, codes, plan):
    folder.mkdir()
    first, second = codes
    (folder/"current_copy.bin").write_bytes(first)
    (folder/"previous_copy.bin").write_bytes(second)
    assembly = (source/"helpers.s").read_text()
    inc = '.incbin "current_copy.bin"'
    # Keep the first entry's footprint when the shorter helper goes first.
    pad = max(0, len(second)-len(first))
    assembly = assembly.replace(inc, inc+f"\n.fill {pad},1,0x90")
    (folder/"helpers.s").write_text(assembly)
    subprocess.run(["as", "--64", "helpers.s", "-o", "helpers.o"],
                   cwd=folder, check=True, timeout=15)
    subprocess.run(["clang", *plan["flags"], ROOT/"copy_batch.c", "helpers.o", "-o", "batch"],
                   cwd=folder, check=True, timeout=30)


def payload(seed, family, mode):
    ids = SLOTS[mode]
    rows = batch.schedule(seed, family)
    return "".join(f"{b} {n} {k} {ids[i]}\n" for b,n,k,order in rows for i in order).encode()


def remap(raw, mode):
    # The inverse permutation is the same for this two-way swap.
    for row in raw.splitlines():
        fields = row.split()
        require(len(fields)==6 and fields[3] in (b"0", b"1", b"2"), "invalid adapter id")
        fields[3] = str(SLOTS[mode][int(fields[3])]).encode()
        yield b" ".join(fields)


def measure(folder, cpu, data, receipt):
    affinity = os.sched_getaffinity(0)
    try:
        with Capture(folder/"host.json", exclude=[cpu]) as capture:
            os.sched_setaffinity(0, {cpu})
            host = compare.host()
            require(host==receipt["source"]["host"], "different measurement host")
            capture.metadata.update(receipt=receipt, host=host)
            with capture.trial("copy", "positions", 0):
                run = subprocess.run([folder/"batch"], input=data, capture_output=True,
                                     check=True, timeout=180)
            require(not run.stderr, "unexpected batch diagnostics")
            (folder/"samples.txt").write_bytes(run.stdout)
            capture.metadata["samples"] = digest(run.stdout)
    finally:
        os.sched_setaffinity(0, affinity)


def trial(folder, source, spec, mode, cpu, collect):
    p = spec["plan"]
    seed = p["seed"]+DELTA[mode]
    current = (source/"current_copy.bin").read_bytes()
    previous = (source/"previous_copy.bin").read_bytes()
    codes = (previous if mode=="swapped" else current, current)
    data = payload(seed, p["family"], mode)
    if collect:
        setup(folder, source, codes, p)
    validate(folder, codes, spec["slots"], p["offset"])
    names = ("helpers.s", "current_copy.bin", "previous_copy.bin", "batch")
    hashes = {name: digest((folder/name).read_bytes()) for name in names}
    receipt = dict(source=spec, mode=mode, seed=seed, schedule=digest(data), files=hashes,
                   driver=digest(Path(__file__).read_bytes()))
    if collect:
        measure(folder, cpu, data, receipt)
    record, raw = checked_capture(folder, cpu)
    require(record["metadata"]["host"]==spec["host"] and record["metadata"]["receipt"]==receipt and all(
        digest((folder/n).read_bytes())==h for n,h in hashes.items()), "changed position trial")
    return batch.pairs(seed, remap(raw, mode), p["family"])


def direction(runs, key):
    lows, highs = zip(*(run[key]["simultaneous95"] for run in runs), strict=True)
    return "faster" if max(highs)<1 else "slower" if min(lows)>1 else "open"


def classify(results):
    require(set(results)==set(SLOTS) and all(len(runs)==2 for runs in results.values()),
            "incomplete position check")
    keys = set(results["original"][0])
    require(keys and all(set(r)==keys for runs in results.values() for r in runs),
            "inconsistent comparison grid")
    require(keys=={k.rsplit("/", 1)[0]+"/"+peer for k in keys for peer in batch.PROGRAMS[1:]},
            "missing control")
    summary = {}
    for key in sorted(keys):
        control = key.rsplit("/", 1)[0]+"/Previous"
        a, b = (direction(results[mode], key) for mode in ("original", "swapped"))
        identical = direction(results["identical"], control)
        outcome = a if a==b and identical=="open" else "open"
        summary[key] = dict(original=a, swapped=b, identical=identical, outcome=outcome)
    return summary


def experiment(sources, target, cpu, collect):
    specs = [inputs(s, cpu) for s in sources]
    paired_inputs(specs)
    tasks = [(i, mode) for i in range(2) for mode in ("swapped", "identical")]
    random.Random(specs[0]["plan"]["seed"]).shuffle(tasks)
    if collect:
        require(cpu in os.sched_getaffinity(0), "CPU outside affinity")
        for name, sha in specs[0]["tools"].items():
            require(digest(Path(shutil.which(name)).read_bytes())==sha, "different build tool")
        target.mkdir(parents=True)
    cells = {}
    for i, mode in tasks:
        folder = target/f"{mode}{i+1}"
        cells[i,mode] = trial(folder, sources[i], specs[i], mode, cpu, collect)
    require(specs==[inputs(s, cpu) for s in sources], "changed original")
    results = {mode:[] for mode in SLOTS}
    captures = {}
    for i, s in enumerate(sources):
        p = specs[i]["plan"]
        cells[i,"original"] = batch.pairs(p["seed"], (s/"samples.txt").read_bytes().splitlines(), p["family"])
        for mode in SLOTS:
            folder = s if mode=="original" else target/f"{mode}{i+1}"
            record = audit(folder/"host.json")
            captures[f"{mode}{i+1}"] = dict(sha256=digest((folder/"host.json").read_bytes()),
                risks=record["risks"], gaps=record["gaps"], changes=record["changes"],
                ac=record["initial"]["ac"], profile=record["initial"]["profile"])
            data = cells[i,mode]
            estimates = intervals.estimates(data, list(data))
            results[mode].append(estimates["cells"])
    return dict(**batch.MARKERS, sources=specs, captures=captures, results=results,
                summary=classify(results), statistics={k:v for k,v in estimates.items() if k!="cells"},
                analysis=digest(Path(intervals.__file__).read_bytes()))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sources", type=Path, nargs=2)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--out", type=Path)
    action.add_argument("--replay", type=Path)
    parser.add_argument("--cpu", type=int, required=True, help="CPU used for both originals")
    args = parser.parse_args()
    path = args.out or args.replay
    result = experiment(args.sources, path, args.cpu, bool(args.out))
    report = path/"positions.json"
    if args.out:
        write_report(report, result)
    else:
        require(result==json.loads(report.read_bytes()), "changed position report")
    for peer in batch.PROGRAMS[1:]:
        counts = Counter(v["outcome"] for k,v in result["summary"].items() if k.endswith("/"+peer))
        print(peer, dict(counts), "unscored")
    print("See", report)


if __name__=="__main__":
    main()
