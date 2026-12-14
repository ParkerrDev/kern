"""Replay all seven bfd commands, checking output against an independent directory scan."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import random
import re
import stat
import subprocess
import tempfile

from evaluation.blood import published as search
from evaluation.cli import measure, paths, scorecard
from evaluation.stats.timings import ratios

PRIOR = "00ab5ee9848df2f39ccaa03012e55b1d923cfeec"
FIRST = "54e79ac1f1fe88df0f4ea6020956e98c7aa47482"
BATCH = "f044f8636b2a8f31c23ab22080b9005939283065"
# Compiler DWARF includes the build directory. Record its digest, but
# pin the inputs and the exact timed executables across checkouts.
PAIRS = {
    FIRST: (PRIOR, "cf3167bca9eb10fdd3744dc93c2c56f0e1af29f34bcc27b1bc4347e59fe63a53",
            ["79201ed0e29420f7a1acd8e2611d63559e0d45eeb040803a20391919857e7533", 43116],
            ["e16017ff18cc303db5d2169ba107de16ff2fe9f45359dd0990e303305a263d52", 40087]),
    BATCH: (FIRST, "db4f96d3188e60f6ae39955cff1a4626b7b66c0b7741fb7ccb92814c1822f3a0",
            ["9e731b689fb51f5e3a14ca900b33529ca152fa41ef379cb4ac73d9dfba26711b", 43313],
            ["0f064ba45045bf7949693ace17c3bc863e80a0696ba13c475d1ce6f4ca276af7", 43020]),
}
SOURCE = Path("utilities/lfind.kn")
TIMER = Path("evaluation/distance/measure.c")
ROUNDS = 30
KEYS = ("paths", "jpg", "links", "default", "unrestricted", "suffix", "empty")
NAMES = ("SlopLang", "Blood", "Previous")
UNITS = ("wall_ms", "cpu_ms", "peak_kib")


def commands():
    result = {}
    for key, (_, _, sides) in zip(KEYS[:3], search.find_cases(), strict=True):
        result[key] = (sides["kern"], sides["blood"])
    for group, key, _, sides in measure.cases():
        if group == "find":
            result[key] = (sides["Kern"], sides["Blood"])
    if tuple(result) != KEYS:
        raise ValueError("changed traversal cases")
    return {key: dict(SlopLang=paths.bounded(a), Blood=paths.bounded(b),
                      Previous=["/previous", *paths.bounded(a)[1:]]) for key, (a, b) in result.items()}


def digest(names):
    return hashlib.sha256(b"\n".join(sorted(names))).hexdigest()


def fixture(root):
    if root.is_symlink() or not root.is_dir():
        raise ValueError("expected an ordinary tree")
    rows = {k: [] for k in KEYS}
    todo = [(os.fsencode(root), b"big")]
    while todo:
        base, prefix = todo.pop()
        with os.scandir(base) as entries:
            for entry in entries:
                name = prefix + b"/" + entry.name
                if b"\n" in name or b"\r" in name:
                    raise ValueError("ambiguous line output")
                info = entry.stat(follow_symlinks=False)
                link = stat.S_ISLNK(info.st_mode)
                if link:
                    rows["links"].append(name)
                elif stat.S_ISDIR(info.st_mode):
                    todo.append((entry.path, name))
                elif not stat.S_ISREG(info.st_mode):
                    raise ValueError("unsupported fixture type")
                rows["paths"].append(name)
                if name.endswith(b".jpg"):
                    rows["jpg"].append(name)
                if b"/." not in name:
                    rows["default"].append(name)
                    if re.search(rb"[0-9]\.rs$", name):
                        rows["suffix"].append(name)
                    if stat.S_ISREG(info.st_mode) and info.st_size == 0:
                        rows["empty"].append(name)
    rows["unrestricted"] = rows["paths"]
    return {key: dict(count=len(names), sha256=digest(names)) for key, names in rows.items()}


def verify_output(output, expected):
    if not output.endswith(b"\n"):
        raise ValueError("incomplete final record")
    records = output[:-1].split(b"\n")
    if len(records) != expected["count"]:
        raise ValueError("wrong path count")
    names = [line.removesuffix(b"/").removeprefix(b"./") for line in records]
    if digest(names) != expected["sha256"]:
        raise ValueError("wrong path multiset")


def orders(keys=KEYS, names=NAMES):
    rng = random.Random(measure.SEED)
    for _ in range(ROUNDS + paths.WARMUP):
        yield {key: rng.sample(names, len(names)) for key in rng.sample(keys, len(keys))}


def validate(data):
    baseline = json.loads(scorecard.FILES.read_bytes())
    if data.get("revision") not in PAIRS:
        raise ValueError("unknown traversal revision")
    parent, source, exe, previous = PAIRS[data["revision"]]
    old = PAIRS[parent][1] if parent in PAIRS else json.loads(
        Path("bench/cli-suffix.json").read_bytes())["sources"]["lfind"]
    if (data["rounds"] != ROUNDS or data["warmup"] != paths.WARMUP or data["acceptance"] != "NOT_RUN"
            or data["commands"] != commands() or tuple(data["columns"]) != UNITS
            or data["seed"] != measure.SEED or len(set(data["cpus"])) != 2
            or data["sources"] != dict(lfind=source, previous=old, timer=search.digest(TIMER))
            or not re.fullmatch("[a-f0-9]{64}", data["compiler"]) or data["binaries"]["lfind"] != exe
            or data["binaries"]["previous"] != previous
            or any(data["binaries"][k] != baseline["binaries"][k] for k in ("bfd", "measure"))
            or set(data["fixture"]) != set(KEYS)
            or [data["fixture"][k]["count"] for k in KEYS] != [395600, 16000, 4000, 385040, 395600, 13680, 16400]
            or any(data["fixture"][k]["sha256"] != baseline["cases"][k]["sha256"] for k in KEYS)):
        raise ValueError("changed traversal inputs or commands")


def checked(data):
    validate(data)
    return check_blocks(data, KEYS)


def check_blocks(data, keys, names=NAMES):
    actual = [[(k, list(row)) for k, row in block.items()] for block in data["samples"]]
    if actual != [list(order.items()) for order in orders(keys, names)]:
        raise ValueError("changed paired trial order")
    return {k: scorecard.checked([block[k] for block in data["samples"]], names, ROUNDS) for k in keys}


def summarize(data):
    return checked(data), intervals(data, KEYS)


def intervals(data, keys, names=NAMES):
    family = {}
    for key in keys:
        rows = [block[key] for block in data["samples"][paths.WARMUP:]]
        for peer in names[1:]:
            for i, unit in enumerate(UNITS):
                family[f"{key}/{peer}/{unit}"] = [
                    dict(block=str(j), candidate=row["SlopLang"][i], baseline=row[peer][i],
                         first="candidate" if list(row).index("SlopLang") < list(row).index(peer) else "baseline",
                         candidate_ok=True, baseline_ok=True) for j, row in enumerate(rows)]
    return ratios(family, list(family), False)


def comparisons():
    """Small per-query summaries for the interactive comparison and replay."""
    data = json.loads(Path("bench/cli-batches.json").read_bytes())
    if data["revision"] != BATCH or checked(data) != data["medians"]:
        raise ValueError("wrong traversal study or changed medians")
    return public_rows(data, KEYS, "listing-")


def public_rows(data, keys, prefix):
    rows = {}
    for key in keys:
        times = [block[key] for block in data["samples"][data["warmup"]:]]
        row = dict(count=data["fixture"][key]["count"], rounds=len(times),
                   sooner=sum(t["SlopLang"][0] < t["Blood"][0] for t in times))
        for metric, unit in zip(("wall", "cpu", "rss"), UNITS, strict=True):
            row[metric] = data["intervals"]["cells"][f"{key}/Blood/{unit}"]["simultaneous95"]
        rows[prefix + key] = row
    return rows


def collect(folder, compiler, previous, revision=BATCH, source=None):
    cpus = sorted(os.sched_getaffinity(0))
    if len(cpus) != 2:
        raise ValueError("pin the runner to two CPUs")
    current, old = folder / "lfind.kn", folder / "previous.kn"
    for out, path, rev in ((current, source, revision), (old, previous, PAIRS[revision][0])):
        out.write_bytes(path.read_bytes() if path else subprocess.check_output(
            ["git", "show", rev + ":" + str(SOURCE)]))
    tools = {"bfd": measure.TOOLS["bfd"], "measure": folder / "measure",
             "lfind": folder / "lfind", "previous": folder / "previous"}
    pins = {p: search.digest(p) for p in (current, old, TIMER, compiler)}
    subprocess.run(["cc", "-O2", TIMER, "-o", tools["measure"]], check=True)
    for key, path in (("lfind", current), ("previous", old)):
        subprocess.run([compiler, "build", path, "--io", "--workers", "--opt", "-o", tools[key]], check=True)
    pins.update({p: search.digest(p) for p in tools.values()})
    root = search.WORK / "big"
    data = dict(revision=revision, acceptance="NOT_RUN", rounds=ROUNDS, warmup=paths.WARMUP, seed=measure.SEED, cpus=cpus,
                columns=UNITS, commands=commands(), fixture=fixture(root), samples=[], compiler=pins[compiler],
                sources={"lfind": pins[current], "previous": pins[old], "timer": pins[TIMER]},
                binaries={k: [pins[p], p.stat().st_size] for k, p in tools.items()})
    validate(data)
    box = ["bwrap", *search.SANDBOX, "--setenv", "HOME", "/", "--setenv", "PATH", "/usr/bin",
           "--ro-bind", str(root), "/fixture/big", "--chdir", "/fixture"]
    for name, exe in tools.items():
        box += ["--ro-bind", str(exe), "/" + name]
    for number, order in enumerate(orders()):
        block = {}
        for key, names in order.items():
            block[key] = {}
            for name in names:
                trial = subprocess.run([*box, "/measure", *data["commands"][key][name]], stdin=subprocess.DEVNULL,
                                       timeout=60, capture_output=True, check=True)
                verify_output(trial.stdout, data["fixture"][key])
                wall, cpu, peak = trial.stderr.split()
                block[key][name] = [float(wall), float(cpu), int(peak)]
        data["samples"].append(block)
        print("Checked block", number - paths.WARMUP, flush=True)
    if fixture(root) != data["fixture"] or any(search.digest(p) != h for p, h in pins.items()):
        raise ValueError("inputs or tools changed during replay")
    data["medians"], data["intervals"] = summarize(data)
    return data


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler", type=Path, default=Path("slop"))
    parser.add_argument("--first", action="store_true", help="replay the original seven queries")
    parser.add_argument("--source", type=Path, help="pinned candidate for a shallow checkout")
    parser.add_argument("--previous", type=Path, help="pinned lfind.kn for a shallow checkout")
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.output.exists():
        raise SystemExit("choose a fresh output file")
    with tempfile.TemporaryDirectory(dir="build") as work:
        study = collect(Path(work), args.compiler.resolve(), args.previous,
                        FIRST if args.first else BATCH, args.source)
    with args.output.open("x") as out:
        json.dump(study, out, separators=(",", ":"))
        out.write("\n")
    for key, row in study["medians"].items():
        print(key, row)
