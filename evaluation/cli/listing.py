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


def orders():
    rng = random.Random(measure.SEED)
    for _ in range(ROUNDS + paths.WARMUP):
        yield {key: rng.sample(NAMES, len(NAMES)) for key in rng.sample(KEYS, len(KEYS))}


def validate(data):
    baseline = json.loads(scorecard.FILES.read_bytes())
    prior = json.loads(Path("bench/cli-suffix.json").read_bytes())
    if (data["rounds"] != ROUNDS or data["warmup"] != paths.WARMUP or data["acceptance"] != "NOT_RUN"
            or data["commands"] != commands() or tuple(data["columns"]) != UNITS
            or data["seed"] != measure.SEED or len(set(data["cpus"])) != 2
            or data["sources"]["previous"] != prior["sources"]["lfind"]
            or any(data["binaries"][k] != baseline["binaries"][k] for k in ("bfd", "measure"))
            or set(data["fixture"]) != set(KEYS)
            or [data["fixture"][k]["count"] for k in KEYS] != [395600, 16000, 4000, 385040, 395600, 13680, 16400]
            or any(data["fixture"][k]["sha256"] != baseline["cases"][k]["sha256"] for k in KEYS)):
        raise ValueError("changed traversal inputs or commands")


def checked(data):
    validate(data)
    actual = [[(k, list(row)) for k, row in block.items()] for block in data["samples"]]
    if actual != [list(order.items()) for order in orders()]:
        raise ValueError("changed traversal trial order")
    return {k: scorecard.checked([block[k] for block in data["samples"]], NAMES, ROUNDS) for k in KEYS}


def summarize(data):
    medians = checked(data)
    family = {}
    for key in KEYS:
        rows = [block[key] for block in data["samples"][paths.WARMUP:]]
        for peer in NAMES[1:]:
            for i, unit in enumerate(UNITS):
                family[f"{key}/{peer}/{unit}"] = [
                    dict(block=str(j), candidate=row["SlopLang"][i], baseline=row[peer][i],
                         first="candidate" if list(row).index("SlopLang") < list(row).index(peer) else "baseline",
                         candidate_ok=True, baseline_ok=True) for j, row in enumerate(rows)]
    return medians, ratios(family, list(family), False)


def collect(folder, compiler, previous):
    cpus = sorted(os.sched_getaffinity(0))
    if len(cpus) != 2:
        raise ValueError("pin the runner to two CPUs")
    old = folder / "previous.kn"
    old.write_bytes(previous.read_bytes() if previous else subprocess.check_output(
        ["git", "show", PRIOR + ":" + str(SOURCE)]))
    tools = {"bfd": measure.TOOLS["bfd"], "measure": folder / "measure",
             "lfind": folder / "lfind", "previous": folder / "previous"}
    pins = {p: search.digest(p) for p in (SOURCE, old, TIMER, compiler)}
    subprocess.run(["cc", "-O2", TIMER, "-o", tools["measure"]], check=True)
    for key, path in (("lfind", SOURCE), ("previous", old)):
        subprocess.run([compiler, "build", path, "--io", "--workers", "--opt", "-o", tools[key]], check=True)
    pins.update({p: search.digest(p) for p in tools.values()})
    root = search.WORK / "big"
    data = dict(acceptance="NOT_RUN", rounds=ROUNDS, warmup=paths.WARMUP, seed=measure.SEED, cpus=cpus,
                columns=UNITS, commands=commands(), fixture=fixture(root), samples=[], compiler=pins[compiler],
                sources={"lfind": pins[SOURCE], "previous": pins[old], "timer": pins[TIMER]},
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
    parser.add_argument("--previous", type=Path, help="pinned lfind.kn for a shallow checkout")
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.output.exists():
        raise SystemExit("choose a fresh output file")
    with tempfile.TemporaryDirectory(dir="build") as work:
        study = collect(Path(work), args.compiler.resolve(), args.previous)
    with args.output.open("x") as out:
        json.dump(study, out, separators=(",", ":"))
        out.write("\n")
    for key, row in study["medians"].items():
        print(key, row)
