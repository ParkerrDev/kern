"""Single-CPU, full-output replay of the SlopLang field utility and Blood bawk."""
import argparse
from collections import Counter
import csv
from hashlib import sha256
import io
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile

from evaluation.blood import published as search
from evaluation.cli import compare, listing, measure, paths, scorecard

ARCHIVE = Path("bench/cli-fields.json")
SOURCE = Path("utilities/lfields.kn")
FLAGS = ["--io", "--opt", "--no-solver"]
SIZES = {"table": 57 * 1024**2, "log": 220 * 1024**2, "large": 1132000000}
NAMES = scorecard.PEERS
# Both implementations receive their field numbers and predicates at launch.
JOBS = {
    "sum": ("table", ["sum", "3"], "{s+=$3} END {print s+0}"),
    "first": ("table", ["pick", "1"], "{print $1}"),
    "count": ("table", ["count", "1"], "{a[$1]++} END {for (k in a) print k,a[k]}"),
    "mask": ("table", ["like", "2", "5##"], "$2 ~ /^5[0-9][0-9]$/"),
    "literal": ("table", ["eq", "2", "404"], '$2=="404"'),
    "project": ("table", ["pick", "5", "1", "3"], "{print $5,$1,$3}"),
    "replace": ("table", ["sub", "api", "web"], '{gsub(/api/,"web");print}'),
    "errors": ("log", ["eq", "4", "WARN"], '$4=="WARN"'),
    "times": ("log", ["sum", "6"], "{s+=$6} END {print s+0}"),
    "large": ("large", ["sum", "6"], "{s+=$6} END {print s+0}"),
}


def commands():
    return {key: dict(stdin=source, SlopLang=["/lfields", *args],
                      Blood=["/bawk", "-F", "\t", "-v", "OFS=\t", expr])
            for key, (source, args, expr) in JOBS.items()}


def make_input(file, name, target):
    # Repeat a variable-width block for the two logs. Keep the table unique.
    # Pad the final unselected field of the last row to hit the exact byte budget.
    codes = (200, 201, 204, 301, 302, 404, 500, 200, 200, 503, 404)
    verbs = ("GET", "POST", "GET", "PATCH", "DELETE", "GET", "PUT")
    rows = 0
    block = []
    with file.open("xb") as out:
        left = target
        while left > 0:
            i = rows
            if name == "table":
                line = (f"acct{(i * 83) % 2039}\t{codes[i % len(codes)]}\t{i * 137 % 10001 - 5000}\t"
                        f"/api/v{i % 3}/event/{i}\t{verbs[i % len(verbs)]}\tregion-{i % 19}\t{i % 1023}\n").encode()
            else:
                if i < 65536:
                    level = "WARN" if i % 41 == 11 else "INFO"
                    block.append((f"{1780000000+i}\tedge-{i%29}\tworker-{i%11}\t{level}\t"
                                  f"{verbs[i%len(verbs)]} /api/v{i%4}/users/{i*19%4679}\t{i*53%201}\t"
                                  f"request={i:08x} status={codes[i%len(codes)]}\n").encode())
                line = block[i % 65536]
            if left - len(line) < 128:
                line = line[:-1] + b"x" * (left - len(line)) + b"\n"
            out.write(line)
            rows += 1
            left -= len(line)
    return rows


def oracle(path, source):
    hashes = {key: sha256() for key, (name, _, _) in JOBS.items() if source == name}
    records = Counter()
    groups = Counter()
    total = 0

    def add(key, line):
        hashes[key].update(line)
        records[key] += 1

    with path.open("rb") as f:
        for raw in f:
            parts = raw.split(b"\t")
            if len(parts) != 7 or not raw.endswith(b"\n"):
                raise ValueError("malformed fixture")
            if source == "table":
                key, code, value = parts[:3]
                total += int(value)
                groups[key] += 1
                add("first", key + b"\n")
                add("project", b"\t".join((parts[4], key, value)) + b"\n")
                if re.fullmatch(rb"5[0-9][0-9]", code):
                    add("mask", raw)
                if code == b"404":
                    add("literal", raw)
                add("replace", raw.replace(b"api", b"web"))
            else:
                total += int(parts[5])
                if source == "log" and parts[3] == b"WARN":
                    add("errors", raw)
    if source == "table":
        for name in sorted(groups):
            add("count", name + b"\t" + str(groups[name]).encode() + b"\n")
    add({"large": "large", "log": "times", "table": "sum"}[source], str(total).encode() + b"\n")
    return {k: dict(count=records[k], sha256=h.hexdigest()) for k, h in hashes.items()}


def verify(raw, key, expected):
    if not raw.endswith(b"\n") or raw.count(b"\n") != expected["count"]:
        raise ValueError((key, "wrong line count"))
    if key == "count":
        raw = b"\n".join(sorted(raw[:-1].split(b"\n"))) + b"\n"
    if sha256(raw).hexdigest() != expected["sha256"]:
        raise ValueError((key, "wrong output"))


def digest(path):
    result = sha256()
    with path.open("rb") as file:
        for part in iter(lambda: file.read(1024**2), b""):
            result.update(part)
    return result.hexdigest()


def inputs(work):
    files = {}
    fixture = {}
    for name, limit in SIZES.items():
        path = work / name
        rows = make_input(path, name, limit)
        if path.stat().st_size != limit:
            raise ValueError("wrong input length")
        files[name] = dict(size=limit, rows=rows, sha256=digest(path))
        fixture.update(oracle(path, name))
        print(name, rows, "records checked", flush=True)
    return files, fixture


def sandbox(tools, cpu):
    box = ["taskset", "-c", str(cpu), "bwrap", *search.SANDBOX, "--setenv", "HOME", "/",
           "--setenv", "PATH", "/usr/bin"]
    for name, exe in tools.items():
        box.extend(("--ro-bind", str(exe), "/" + name))
    return [*box, "/measure"]


def sample(box, root, pair, key, name, expected):
    with (root / pair["stdin"]).open("rb") as stream:
        trial = subprocess.run([*box, *pair[name]], stdin=stream, capture_output=True, timeout=60)
    if trial.returncode:
        raise ValueError((key, name, trial.returncode, trial.stderr[:200]))
    verify(trial.stdout, key, expected)
    wall, cpu, rss = trial.stderr.split()
    return [float(wall), float(cpu), int(rss)]


def fingerprint(value):
    return sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


# Freeze the design independently of the measurements. New commands or
# changed fixtures require a new study, even if the output happens to match.
REVISION = "ac460f11bff937bf21c063c7837da2daee7dc247"
PINS = {
    "compiler_image": "f0497f761420173be2b447f5c4ba312263a1d3d756d708d890ffeb003ddf26f1",
    "sources": "b9d35f3a20382cb4ff4901fd7d32d15773909d88cb24d4628de871eb560cacd3",
    "binaries": "ff92f57dac9f12e3d022bbc129e41780601ada326712a40028c28981052eb640",
    "inputs": "4f377774e6f6b2b21613cdeb9da9f8b0b129611fafa0385fda4666539f07ff89",
    "fixture": "d7ad98aa82bd17461d6c62f0a248d6a056a0b8957afd77be2ac5ad90477055fe",
    "commands": "5edd898d62eb7e4d81d1870b4d1d8f177cb4df662ef679600b7784fc504dcd0d",
}


def validate(data):
    for key, expected in PINS.items():
        if fingerprint(data[key]) != expected:
            raise ValueError(f"changed field study {key}")
    reference = json.loads(compare.REFERENCE.read_bytes())
    if (data["revision"] != REVISION or data["acceptance"] != "NOT_RUN" or data["commands"] != commands()
            or data["rounds"] != listing.ROUNDS or data["warmup"] != paths.WARMUP or data["flags"] != FLAGS
            or data["seed"] != measure.SEED or tuple(data["columns"]) != listing.UNITS
            or not re.fullmatch("[a-f0-9]{64}", data["compiler"])
            or len(data["cpus"]) != 2 or len(set(data["cpus"])) != 2
            or any(type(c) != int or c < 0 for c in data["cpus"])
            or data["binaries"]["measure"][0] != reference["files"]["measure"]
            or data["binaries"]["bawk"][0] != reference["tools"]["bawk"]):
        raise ValueError("changed field study configuration")


def checked(data):
    validate(data)
    return listing.check_blocks(data, tuple(JOBS), NAMES)


def export():
    data = json.loads(ARCHIVE.read_bytes())
    scores = checked(data)
    if data["medians"] != scores or data["intervals"]["family_size"] != len(JOBS) * len(listing.UNITS):
        raise ValueError("changed field medians or comparison family")
    detail = listing.public_rows(data, JOBS, "")
    output = io.StringIO()
    sheet = csv.writer(output, lineterminator="\n")
    sheet.writerow(["workload", "input_bytes", "records", "metric", "rounds", "sloplang_median",
                    "blood_median", "paired_geometric_ratio", "simultaneous_95_low", "simultaneous_95_high"])
    for key, row in scores.items():
        source = data["inputs"][JOBS[key][0]]
        detail[key].update(rows=source["rows"], bytes=source["size"])
        for field, unit in zip(("wall", "cpu", "rss"), listing.UNITS, strict=True):
            cell = data["intervals"]["cells"][key + "/Blood/" + unit]
            values = (row["SlopLang"][field], row["Blood"][field], cell["ratio"], *cell["simultaneous95"])
            sheet.writerow([key, source["size"], source["rows"], unit, data["rounds"],
                            *[format(x, ".12g") for x in values]])
    return dict(scores=scores, detail=detail), output.getvalue()


def build(work, frozen):
    compiler = frozen / "slop"
    source = frozen / SOURCE
    tools = dict(measure=work / "measure", bawk=measure.TOOLS["bawk"], lfields=work / "lfields")
    pins = {p: digest(p) for p in (compiler, source, listing.TIMER)}
    subprocess.run(["cc", "-O2", listing.TIMER, "-o", tools["measure"]], check=True)
    subprocess.run([compiler, "build", source, *FLAGS, "-o", tools["lfields"]], check=True)
    pins.update({p: digest(p) for p in tools.values()})
    # Debug symbols include the absolute checkout path. Record the complete
    # executable but pin its loaded image across different build directories.
    image = work / "compiler.bin"
    subprocess.run(["objcopy", "-O", "binary", compiler, image], check=True)
    info = dict(compiler=pins[compiler], compiler_image=digest(image),
                sources=dict(timer=pins[listing.TIMER], lfields=pins[source]),
                binaries={k: [pins[p], p.stat().st_size] for k, p in tools.items()})
    return tools, pins, info


def collect(work, frozen, progress):
    cpus = sorted(os.sched_getaffinity(0))
    if len(cpus) != 2:
        raise ValueError("pin the replay to two logical CPUs")
    tools, pins, info = build(work, frozen)
    files, fixture = inputs(work)
    data = dict(revision=REVISION, acceptance="NOT_RUN", rounds=listing.ROUNDS, warmup=paths.WARMUP,
                seed=measure.SEED, cpus=cpus, columns=listing.UNITS, flags=FLAGS, nice=os.nice(0),
                commands=commands(), fixture=fixture, inputs=files, samples=[], **info)
    validate(data)
    pins.update({work / k: v["sha256"] for k, v in files.items()})
    box = sandbox(tools, cpus[0])
    os.sched_setaffinity(0, {cpus[1]})
    try:
        for number, order in enumerate(listing.orders(tuple(JOBS), NAMES)):
            block = {}
            for key, names in order.items():
                block[key] = {name: sample(box, work, data["commands"][key], key, name, fixture[key])
                              for name in names}
            data["samples"].append(block)
            print(json.dumps(block, separators=(",", ":")), file=progress, flush=True)
            print("Checked block", number + 1, flush=True)
    finally:
        os.sched_setaffinity(0, cpus)
    if any(digest(p) != h for p, h in pins.items()):
        raise ValueError("input or tool changed during measurement")
    data["medians"] = checked(data)
    data["intervals"] = listing.intervals(data, tuple(JOBS), NAMES)
    return data


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--frozen", type=Path, required=True, help="source archive with the built compiler")
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.output.exists():
        raise SystemExit("choose a fresh output path")
    with tempfile.TemporaryDirectory(dir="build") as tmp, args.output.with_suffix(".jsonl").open("x") as log:
        result = collect(Path(tmp), args.frozen.resolve(), log)
    with args.output.open("x") as out:
        json.dump(result, out, separators=(",", ":"))
        out.write("\n")
