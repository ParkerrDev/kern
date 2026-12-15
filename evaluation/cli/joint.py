"""One paired study of all 24 local commands across the five released Blood tools."""
import argparse
from collections import Counter
import csv
from hashlib import sha256
import io
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
from typing import Callable, NamedTuple

from evaluation.blood import published as search
from evaluation.cli import compare, disk, listing, measure, paths, scans, scorecard

ARCHIVE = Path("bench/cli-joint.json")
REVISION = "d9b7d5e169860794107358123017104c2cbfce23"
KEYS = (*scorecard.KEYS, *measure.TEXT, *measure.JSON)
PEERS = scorecard.PEERS
PROGRAMS = {k: Path("utilities" if k.startswith("l") else "evaluation/cli", k + ".kn")
            for k in ("lgrep", "lfind", "usage", "stream")}
FLAGS = {k: (["--io", "--opt"] if k == "stream" else list(scans.FLAGS)) for k in PROGRAMS}
BLOOD = (*paths.TOOLS, "bjq", "bawk")
SYSTEM = {k: Path("/usr/bin", k) for k in ("zstd", "bash")}


def commands():
    field = {}
    for key, pair in {**scans.commands(), **listing.commands()}.items():
        field[key] = {name: pair[name] for name in PEERS}
    field["apparent"] = dict(SlopLang=disk.COMMANDS["SlopLang"], Blood=disk.COMMANDS["Blood-JSON"])
    reference = json.loads(compare.REFERENCE.read_bytes())
    for _, key, stdin, name, args in compare.checked_field(reference):
        if name in ("Stream", "Blood"):
            row = field.setdefault(key, dict(stdin=stdin))
            row["SlopLang" if name == "Stream" else name] = args
    return {k: field[k] for k in KEYS}


def records(root):
    """Derive every text and JSON answer from the input independently of the programs."""
    hashes = {key: sha256() for key in (*measure.TEXT, *measure.JSON)}
    counts = Counter()
    keys = Counter()

    def emit(key, line):
        hashes[key].update(line)
        counts[key] += 1

    def compact(row):
        return (json.dumps(row, separators=(",", ":")) + "\n").encode()

    total = 0
    with (root / "rows").open("rb") as rows:
        for row in rows:
            name, status, value = row.split(b",")
            keys[name] += 1
            total += int(value)
            emit("first", name + b"\n")
            if 500 <= int(status) < 600:
                emit("regex", row)
            if status == b"404":
                emit("status404", row)
    emit("sum", f"{total}\n".encode())
    # Count output is compared as a multiset without the final newline.
    hashes["count"].update(b"\n".join(k + b" " + str(v).encode() for k, v in sorted(keys.items())))
    counts["count"] = len(keys)
    with (root / "logs").open("rb") as logs:
        for line in logs:
            row = json.loads(line)
            name = row["user"]["name"].encode() + b"\n"
            emit("name", name)
            emit("sorted", name)
            if row["status"] >= 400:
                emit("project", compact(dict(id=row["user"]["id"], path=row["path"], ms=row["ms"])))
            emit("compact", compact(row))
    entries = json.loads((root / "entries").read_bytes())
    emit("entries", compact({row["key"]: row["value"] for row in entries}))
    return {k: dict(count=counts[k], sha256=h.hexdigest()) for k, h in hashes.items()}


def verify_records(raw, key, expected):
    if not raw.endswith(b"\n") or raw.count(b"\n") != expected["count"]:
        raise ValueError((key, "wrong record count"))
    if key == "count":
        raw = b"\n".join(sorted(raw[:-1].split(b"\n")))
    if sha256(raw).hexdigest() != expected["sha256"]:
        raise ValueError((key, "changed record output"))


def fingerprint(value):
    return sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


# Hash the exact JSON objects in the public archive, including compiler outputs,
# the reference tool builds, command flags, answers and all 43 generated inputs.
PINS = dict(inputs="281b4283c6673b2f8c02c3f1e95df4643f315df3a0a918ff7b0b501cc1c81da1",
            fixture="9a65b042cfc6a93a59524fdf2f05bc0510455d644bf8c4a19f7913be9eed1e44",
            commands="181b9336397c3a3b0f662ed34554dfc2f8f56b5c608c0b18d83961e479e4f2f9",
            binaries="dea6bb7091d7a3754ababefcd15e6fc596b2e4091c9f110f5dbcd73ec1803517",
            sources="535d14d2c2b890efb0a342db522156cc0b6140d30dee50cf1b328986095ceb58",
            system="240421cfda0eefa663ccb3023c8d41dc8c46e273f4c394180c1e1ec1159d2c6b")


class Design(NamedTuple):
    archive: Path
    revision: str
    rounds: int
    programs: dict
    flags: dict
    commands: Callable
    pins: dict


ORIGINAL = Design(ARCHIVE, REVISION, listing.ROUNDS, PROGRAMS, FLAGS, commands, PINS)


def prepare(work, frozen, design=ORIGINAL):
    cpus = sorted(os.sched_getaffinity(0))
    if len(cpus) != 2:
        raise ValueError("pin the replay to two logical CPUs")
    reference = json.loads(compare.REFERENCE.read_bytes())
    files = search.fixture_files()
    root = work / "fixture"
    (root / "big").mkdir(parents=True)
    # The original tree shares inodes with big. Disk usage requires a private copy.
    shutil.copytree(search.WORK / "tree", root / "tree")
    measure.compressed_fixtures(root)
    measure.records_fixtures(root)
    tree = disk.fixture(root / "tree", reference["cases"]["apparent"]["sha256"])
    fixture = {**scans.oracle(files), **listing.fixture(search.WORK / "big"),
               "apparent": dict(count=1, **tree), **records(root)}
    tools = {k: measure.TOOLS[k] for k in BLOOD}
    compiler = frozen / "slop"
    sources = dict(timer=listing.TIMER, **{k: frozen / p for k, p in design.programs.items()})
    inputs = {**{k: root / k for k in compare.INPUTS}, **{p.name: p for p in root.glob("*.zst")}}
    pins = {p: search.digest(p) for p in (compiler, *sources.values(), *inputs.values(), *SYSTEM.values())}
    tools["measure"] = work / "measure"
    subprocess.run(["cc", "-O2", listing.TIMER, "-o", tools["measure"]], check=True)
    for key in design.programs:
        tools[key] = work / key
        subprocess.run([compiler, "build", sources[key], *design.flags[key], "-o", tools[key]], check=True)
    pins.update({p: search.digest(p) for p in tools.values()})
    data = dict(revision=design.revision, acceptance="NOT_RUN", rounds=design.rounds, warmup=paths.WARMUP,
                seed=measure.SEED, cpus=cpus, columns=listing.UNITS, flags=design.flags, nice=os.nice(0),
                compiler=pins[compiler], commands=design.commands(), fixture=fixture, samples=[],
                sources={k: pins[p] for k, p in sources.items()}, system={k: pins[p] for k, p in SYSTEM.items()},
                inputs={k: pins[p] for k, p in sorted(inputs.items())},
                binaries={k: [pins[p], p.stat().st_size] for k, p in tools.items()})
    box = ["bwrap", *search.SANDBOX, "--setenv", "HOME", "/", "--setenv", "PATH", "/usr/bin",
           "--ro-bind", str(root), "/fixture", "--ro-bind", str(search.WORK / "big"), "/fixture/big",
           "--chdir", "/fixture"]
    for name, path in tools.items():
        box += ["--ro-bind", str(path), "/" + name]
    return data, pins, root, files, box + ["/measure"]


def validate(data, design=ORIGINAL):
    for key, expected in design.pins.items():
        if fingerprint(data[key]) != expected:
            raise ValueError(f"changed joint study {key}")
    reference = json.loads(compare.REFERENCE.read_bytes())
    original = json.loads(scorecard.FILES.read_bytes())
    if (data["revision"] != design.revision or data["acceptance"] != "NOT_RUN" or data["commands"] != design.commands()
            or data["rounds"] != design.rounds or data["warmup"] != paths.WARMUP or data["flags"] != design.flags
            or data["seed"] != measure.SEED or tuple(data["columns"]) != listing.UNITS
            or not re.fullmatch("[a-f0-9]{64}", data["compiler"]) or len(data["cpus"]) != 2
            or len(set(data["cpus"])) != 2 or any(type(c) != int or c < 0 for c in data["cpus"])
            or data["system"]["zstd"] != reference["system"]["zstd"]
            or data["binaries"]["measure"][0] != reference["files"]["measure"]
            or any(data["binaries"][k][0] != reference["tools"][k] for k in BLOOD)):
        raise ValueError("changed joint study configuration")
    for key in KEYS:
        cases = original["cases"] if key in scorecard.KEYS else reference["cases"]
        if data["fixture"][key]["sha256"] != cases[key]["sha256"]:
            raise ValueError((key, "disagrees with original output"))


def sample(box, root, files, key, name, pair, expected):
    if key == "apparent" and pair["SlopLang"][0] == "/usage":
        # The original command requested JSON, including file and directory totals.
        return disk.sample(box, "Blood-JSON" if name == "Blood" else name, expected)
    args = pair[name]
    if args[-1] == "@files":
        args = [*args[:-1], *files]
    source = root / pair["stdin"] if "stdin" in pair else Path(os.devnull)
    with source.open("rb") as stream:
        trial = subprocess.run([*box, *args], stdin=stream, timeout=60, capture_output=True)
    if trial.returncode:
        raise ValueError((key, name, trial.returncode, trial.stderr[:200]))
    if key == "apparent":
        if trial.stdout != b"%d\ttree\n" % expected["total"]:
            raise ValueError((name, "wrong byte total or path"))
    elif key in scans.KEYS:
        scans.verify_output(trial.stdout, key, name, expected)
    elif key in listing.KEYS:
        listing.verify_output(trial.stdout, expected)
    else:
        verify_records(trial.stdout, key, expected)
    wall, cpu, peak = trial.stderr.split()
    return [float(wall), float(cpu), int(peak)]


def checked(data, design=ORIGINAL):
    validate(data, design)
    return listing.check_blocks(data, KEYS, PEERS)


def export(design=ORIGINAL):
    data = json.loads(design.archive.read_bytes())
    scores = checked(data, design)
    if data["medians"] != scores or data["intervals"]["family_size"] != len(KEYS) * len(listing.UNITS):
        raise ValueError("changed medians or comparison family")
    detail = listing.public_rows(data, KEYS, "")
    for key, pair in data["commands"].items():
        detail[key]["tool"] = "zstd + lgrep" if pair["SlopLang"][0] == "bash" else pair["SlopLang"][0].lstrip("/")
        detail[key]["peer"] = pair["Blood"][0].lstrip("/")
    detail["apparent"]["bytes"] = data["fixture"]["apparent"]["total"]
    output = io.StringIO()
    sheet = csv.writer(output, lineterminator="\n")
    sheet.writerow(["workload", "metric", "rounds", "sloplang_median", "blood_median",
                    "paired_geometric_ratio", "simultaneous_95_low", "simultaneous_95_high"])
    for key, row in scores.items():
        for field, unit in zip(("wall", "cpu", "rss"), listing.UNITS, strict=True):
            cell = data["intervals"]["cells"][key + "/Blood/" + unit]
            values = (row["SlopLang"][field], row["Blood"][field], cell["ratio"], *cell["simultaneous95"])
            sheet.writerow([key, unit, data["rounds"], *[format(x, ".12g") for x in values]])
    return dict(scores=scores, detail=detail), output.getvalue()


def collect(work, frozen, progress, design=ORIGINAL):
    data, pins, root, files, box = prepare(work, frozen, design)
    validate(data, design)
    for number, order in enumerate(listing.orders(KEYS, PEERS, design.rounds)):
        block = {}
        for key, names in order.items():
            block[key] = {name: sample(box, root, files, key, name, data["commands"][key],
                                       data["fixture"][key]) for name in names}
        data["samples"].append(block)
        print(json.dumps(block, separators=(",", ":")), file=progress, flush=True)
        print("Checked block", number - paths.WARMUP, flush=True)
    tree = data["fixture"]["apparent"]
    if (search.fixture_files() != files or any(search.digest(p) != h for p, h in pins.items())
            or dict(count=1, **disk.fixture(root / "tree", tree["sha256"])) != tree
            or listing.fixture(search.WORK / "big") != {k: data["fixture"][k] for k in listing.KEYS}):
        raise ValueError("inputs or tools changed during measurement")
    data["medians"] = checked(data, design)
    data["intervals"] = listing.intervals(data, KEYS, PEERS)
    return data


def main(design=ORIGINAL, description=__doc__):
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument("--frozen", type=Path, required=True, help="source archive with the built compiler")
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.output.exists():
        raise SystemExit("choose a fresh output path")
    with tempfile.TemporaryDirectory(dir="build") as tmp, args.output.with_suffix(".jsonl").open("x") as log:
        result = collect(Path(tmp), args.frozen.resolve(), log, design)
    with args.output.open("x") as out:
        json.dump(result, out, separators=(",", ":"))
        out.write("\n")


if __name__ == "__main__":
    main()
