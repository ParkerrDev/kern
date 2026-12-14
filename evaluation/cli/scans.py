"""Replay the six bgrep comparisons with two compiler revisions and an independent oracle."""
import argparse
import csv
import io
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile

from evaluation.blood import published as search
from evaluation.cli import compare, listing, measure, paths, scorecard

ARCHIVE = Path("bench/cli-scans.json")
KEYS = (*paths.ORDER[:5], "compressed")
TARGETS = ("lgrep", "lfind")
FLAGS = ("--io", "--workers", "--opt")
REVISIONS = dict(current="924a8fa7081f69aa6be4068435daa023404a06c9",
                 previous="cedfee34b47dd94637b271e8939af03f6ceae6ba")
BUILDS = {
    "lgrep": ["bc928717312b545acc13e2c3c9ad0ab0107a2aa16d1824c8992960596d7eca34", 23419],
    "lfind": ["0be6c3e9ce07f6ef178ab39960be6be83838c9d5b1508f92b3b3505ef8d4e298", 43693],
    "old-lgrep": ["4ce83388e028a155789771684f546b35a826d486365c99b153ce924c48eb6518", 22727],
    "old-lfind": ["9e731b689fb51f5e3a14ca900b33529ca152fa41ef379cb4ac73d9dfba26711b", 43313],
}


def commands():
    # Use one placeholder for the pinned, sorted list of all file operands.
    rows = {}
    for key, (_, _, sides) in zip(KEYS[:-1], search.grep_cases(["@files"]), strict=True):
        rows[key] = (sides["kern"], sides["blood"])
    case, = [cmds for _, key, _, cmds in measure.cases() if key == "compressed"]
    rows["compressed"] = (case["Kern"], case["Blood"])
    return {k: dict(SlopLang=paths.bounded(a), Blood=paths.bounded(b),
                    Previous=[s.replace("/lgrep", "/old-lgrep").replace("/lfind", "/old-lfind")
                              for s in paths.bounded(a)]) for k, (a, b) in rows.items()}


def oracle(files):
    rows = {key: [] for key in KEYS}
    for name in files:
        data = (search.WORK / name).read_bytes()
        lines = data.removesuffix(b"\n").split(b"\n") if data else []
        prefix = os.fsencode(name) + b":"
        count = sum(b"fn" in line for line in lines)
        rows["files"].append(os.fsencode(name))
        if count:
            rows["matching"].append(os.fsencode(name))
        rows["lines"].append(prefix + str(count).encode())
        rows["literal"].extend(prefix + line for line in lines if b"fn " in line)
        rows["alternatives"].extend(prefix + line for line in lines
                                    if b"struct " in line or b"enum " in line or b"trait " in line)
    rows["compressed"] = [f"fn test{j}()".encode() for _ in range(40) for j in range(0, 20000, 67)]
    return {k: dict(count=len(v), sha256=listing.digest(v),
                    ordered=None if k == "files" else sha256(b"\n".join(v) + b"\n").hexdigest())
            for k, v in rows.items()}


def verify_output(raw, key, name, expected):
    if not raw.endswith(b"\n"):
        raise ValueError("missing record terminator")
    digest, size = search.normal("paths" if key == "files" else "lines", raw)
    if size != expected["count"] or digest != expected["sha256"]:
        raise ValueError((key, name, "changed search result"))
    if key != "files" and name != "Blood" and sha256(raw).hexdigest() != expected["ordered"]:
        raise ValueError((key, name, "wrong operand order"))


# Independent outputs, including exact operand order except for file enumeration.
FIXTURE = "28daca3e2230d5ec5e4f8c3494f5ca277195deba288c4c4647057379db8e3023"


def validate(data):
    baseline = json.loads(scorecard.FILES.read_bytes())
    reference = json.loads(compare.REFERENCE.read_bytes())
    builds = {**BUILDS, **{k: baseline["binaries"][k] for k in ("bgrep", "measure")}}
    sources = dict(lgrep=baseline["sources"]["lgrep"], lfind=listing.PAIRS[listing.BATCH][1],
                   timer=search.digest(listing.TIMER))
    if (data["revisions"] != REVISIONS or sha256(json.dumps(data["fixture"], sort_keys=True).encode()).hexdigest() != FIXTURE
            or data["binaries"] != builds or data["sources"] != sources or data["commands"] != commands()
            or data["rounds"] != listing.ROUNDS or data["warmup"] != paths.WARMUP
            or data["seed"] != measure.SEED or len(set(data["cpus"])) != 2
            or data["acceptance"] != "NOT_RUN" or tuple(data["columns"]) != listing.UNITS
            or tuple(data["flags"]) != FLAGS or tuple(data["tree"]) != search.CORPUS
            or data["zstd"] != reference["system"]["zstd"] or set(data["fixture"]) != set(KEYS)
            or set(data["compilers"]) != {"current", "previous"}
            or any(not re.fullmatch("[0-9a-f]{64}", s) for s in data["compilers"].values())
            or [data["fixture"][k]["count"] for k in KEYS] != [92382, 2551, 3725, 11594, 3725, 11960]
            or any(data["fixture"][k]["sha256"] != baseline["cases"][k]["sha256"] for k in KEYS)):
        raise ValueError("changed search comparison")


def checked(data):
    validate(data)
    return listing.check_blocks(data, KEYS)


def summarize(data):
    return checked(data), listing.intervals(data, KEYS)


def export():
    data = json.loads(ARCHIVE.read_bytes())
    scores = checked(data)
    if scores != data["medians"]:
        raise ValueError("changed search medians")
    detail = listing.public_rows(data, KEYS, "")
    out = io.StringIO()
    csv_out = csv.writer(out, lineterminator="\n")
    csv_out.writerow(["workload", "program", "rounds", "median_ms", "median_cpu_ms",
                      "median_peak_rss_kib", "executable_bytes"])
    for key, row in scores.items():
        tool = "lfind" if key == "files" else "lgrep"
        for name, values in row.items():
            binary = {"SlopLang": tool, "Previous": "old-" + tool}.get(name, "bgrep")
            csv_out.writerow([key, name, data["rounds"], *[format(v, ".12g") for v in values.values()],
                              data["binaries"][binary][1]])
    return dict(scores=scores, detail=detail), out.getvalue()


def collect(work, current, previous, sources):
    cpus = sorted(os.sched_getaffinity(0))
    if len(cpus) != 2:
        raise ValueError("pin to two logical CPUs")
    programs = {key: sources / (key + ".kn") for key in TARGETS}
    tools = dict(measure=work / "measure", bgrep=measure.TOOLS["bgrep"])
    zstd = Path("/usr/bin/zstd")
    files = search.fixture_files()
    fixture = work / "fixture"
    (fixture / "tree").mkdir(parents=True)
    measure.compressed_fixtures(fixture)
    inputs = [current, previous, zstd, listing.TIMER, *programs.values(), *fixture.glob("*.zst")]
    pins = {p: search.digest(p) for p in inputs}
    subprocess.run(["cc", "-O2", listing.TIMER, "-o", tools["measure"]], check=True)
    for prefix, compiler in (("", current), ("old-", previous)):
        for key, source in programs.items():
            target = tools[prefix + key] = work / (prefix + key)
            subprocess.run([compiler, "build", source, *FLAGS, "-o", target], check=True)
    pins.update({p: search.digest(p) for p in tools.values()})
    data = dict(acceptance="NOT_RUN", revisions=REVISIONS, rounds=listing.ROUNDS, warmup=paths.WARMUP, seed=measure.SEED,
                columns=listing.UNITS, cpus=cpus, tree=search.CORPUS, commands=commands(), fixture=oracle(files),
                compilers=dict(current=pins[current], previous=pins[previous]), zstd=pins[zstd], flags=FLAGS,
                sources=dict(timer=pins[listing.TIMER], **{k: pins[p] for k, p in programs.items()}),
                binaries={k: [pins[p], p.stat().st_size] for k, p in tools.items()}, samples=[])
    validate(data)
    box = ["bwrap", *search.SANDBOX, "--setenv", "HOME", "/", "--setenv", "PATH", "/usr/bin",
           "--ro-bind", str(fixture), "/fixture", "--ro-bind", str(search.WORK / "tree"), "/fixture/tree",
           "--chdir", "/fixture"]
    for key, exe in tools.items():
        box += ["--ro-bind", str(exe), "/" + key]
    for number, order in enumerate(listing.orders(KEYS)):
        block = {}
        for key, names in order.items():
            block[key] = {}
            for name in names:
                args = data["commands"][key][name]
                cmd = [*args[:-1], *files] if args[-1] == "@files" else args
                trial = subprocess.run([*box, "/measure", *cmd], stdin=subprocess.DEVNULL, timeout=60,
                                       capture_output=True)
                if trial.returncode:
                    raise ValueError((key, name, trial.returncode, trial.stderr[:200]))
                verify_output(trial.stdout, key, name, data["fixture"][key])
                wall, cpu, peak = trial.stderr.split()
                block[key][name] = [float(wall), float(cpu), int(peak)]
        data["samples"].append(block)
        print("Checked block", number - paths.WARMUP, flush=True)
    if search.fixture_files() != files or any(search.digest(p) != h for p, h in pins.items()):
        raise ValueError("changed corpus, tools or inputs")
    data["medians"], data["intervals"] = summarize(data)
    return data


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler", type=Path, default=Path("slop"))
    parser.add_argument("--previous", type=Path, required=True)
    parser.add_argument("--sources", type=Path, default=Path("utilities"))
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.output.exists():
        raise SystemExit("choose a fresh output file")
    with tempfile.TemporaryDirectory(dir="build") as tmp:
        report = collect(Path(tmp), args.compiler.resolve(), args.previous.resolve(), args.sources)
    with args.output.open("x") as out:
        json.dump(report, out, separators=(",", ":"))
        out.write("\n")
