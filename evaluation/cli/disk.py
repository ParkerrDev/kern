"""Recheck the apparent-byte total against summary and JSON modes on the same tree."""
import argparse
import csv
import hashlib
import io
import json
import os
from pathlib import Path
import random
import stat
import subprocess
import tempfile

from evaluation.blood import published as search
from evaluation.cli import listing, measure, paths, scorecard
from evaluation.stats.timings import ratios

PRIOR = "6578959015dd045f82eb84499b6501a18dd5dd8f"
SOURCE = Path("evaluation/cli/usage.kn")
TIMER = Path("evaluation/distance/measure.c")
ROUNDS = 60
COLUMNS = ("wall_ms", "cpu_ms", "peak_kib")
COMMANDS = {
    "SlopLang": ["/usage", "tree"],
    "Previous": ["/previous", "tree"],
    "Blood": ["/bdu", "-s", "-b", "tree"],
    "Blood-2": ["/bdu", "-j", "2", "-s", "-b", "tree"],
    "Blood-1": ["/bdu", "-j", "1", "-s", "-b", "tree"],
    "Blood-JSON": ["/bdu", "-a", "--json", "tree"],
}


def fixture(tree, expected):
    if tree.is_symlink() or search.tree_digest(tree) != search.CORPUS:
        raise ValueError("wrong regular file inputs")
    dirs = []
    total = 0
    for entry in [tree, *tree.rglob("*")]:
        info = entry.lstat()
        if stat.S_ISDIR(info.st_mode):
            dirs.append(os.fsencode(entry.relative_to(tree)))
        elif stat.S_ISREG(info.st_mode) and info.st_nlink == 1:
            total += info.st_size
        else:
            raise ValueError("unsupported name or link in disk fixture")
    if len(dirs) != 969 or hashlib.sha256(str(total).encode()).hexdigest() != expected:
        raise ValueError("directory count or independently counted total changed")
    return dict(total=total, files=search.CORPUS[1], directories=len(dirs), corpus=search.CORPUS[0],
                names=hashlib.sha256(b"\0".join(sorted(dirs))).hexdigest(), sha256=expected)


def prepare(folder, compiler, previous, cohort):
    source = folder / "previous.kn"
    if previous:
        source.write_bytes(previous.read_bytes())
    else:
        source.write_bytes(subprocess.check_output(["git", "show", PRIOR + ":" + str(SOURCE)]))
    if search.digest(source) != cohort["sources"]["usage"]:
        raise ValueError("previous walker changed")
    tools = {"bdu": measure.TOOLS["bdu"], "measure": folder / "measure",
             "usage": folder / "usage", "previous": folder / "previous"}
    pinned = {p: search.digest(p) for p in (SOURCE, source, TIMER, compiler)}
    subprocess.run(["cc", "-O2", TIMER, "-o", tools["measure"]], check=True)
    for key, path, flags in (("usage", SOURCE, ["--workers"]), ("previous", source, [])):
        subprocess.run([compiler, "build", path, "--io", *flags, "--opt", "-o", tools[key]], check=True)
    pinned.update({p: search.digest(p) for p in tools.values()})
    binaries = {k: [pinned[p], p.stat().st_size] for k, p in tools.items()}
    if any(binaries[k] != cohort["binaries"][k] for k in ("bdu", "measure")):
        raise ValueError("Blood or timer changed")
    box = ["bwrap", *search.SANDBOX, "--setenv", "HOME", "/", "--setenv", "PATH", "/usr/bin",
           "--ro-bind", str(measure.BASE / "tree"), "/fixture/tree", "--chdir", "/fixture"]
    for name, exe in tools.items():
        box += ["--ro-bind", str(exe), "/" + name]
    metadata = dict(compiler=pinned[compiler], sources={"usage": pinned[SOURCE], "previous": pinned[source],
                    "timer": pinned[TIMER]}, binaries=binaries)
    return box + ["/measure"], pinned, metadata


def sample(box, name, tree):
    launch = subprocess.run([*box, *COMMANDS[name]], stdin=subprocess.DEVNULL,
                            timeout=60, capture_output=True)
    if launch.returncode:
        raise ValueError((name, launch.returncode, launch.stderr[:120]))
    if name == "Blood-JSON":
        data = json.loads(launch.stdout)
        actual = [data[k] for k in ("total_bytes", "file_count", "dir_count", "symlink_count", "error_count")]
        if actual != [tree["total"], tree["files"], tree["directories"], 0, 0]:
            raise ValueError((name, actual))
    else:
        ending = b"\ttree\n" if name.startswith("Blood") else b"\n"
        if launch.stdout != str(tree["total"]).encode() + ending:
            raise ValueError((name, "wrong total or extra output"))
    wall, cpu, peak = launch.stderr.split()
    return [float(wall), float(cpu), int(peak)]


def orders():
    rng = random.Random(measure.SEED)
    for _ in range(ROUNDS + paths.WARMUP):
        yield rng.sample(list(COMMANDS), len(COMMANDS))


def summarize(data):
    rows = data["samples"]
    if (data["rounds"] != ROUNDS or data["warmup"] != paths.WARMUP or data["acceptance"] != "NOT_RUN"
            or data["commands"] != COMMANDS or tuple(data["columns"]) != COLUMNS
            or data["seed"] != measure.SEED or [list(row) for row in rows] != list(orders())):
        raise ValueError("unexpected study configuration or sample order")
    medians = scorecard.checked(rows, COMMANDS, ROUNDS)
    family = {}
    for peer in list(COMMANDS)[1:]:
        for i, unit in enumerate(COLUMNS):
            family[peer + "/" + unit] = [
                dict(block=str(block), candidate=row["SlopLang"][i], baseline=row[peer][i],
                     first="candidate" if list(row).index("SlopLang") < list(row).index(peer) else "baseline",
                     candidate_ok=True, baseline_ok=True)
                for block, row in enumerate(rows[paths.WARMUP:])]
    return medians, ratios(family, list(family), False)


def collect(folder, compiler, previous):
    cpus = sorted(os.sched_getaffinity(0))
    if len(cpus) != 2:
        raise ValueError("pin the runner to two CPUs")
    cohort = json.loads(scorecard.FILES.read_bytes())
    expected = cohort["cases"]["apparent"]["sha256"]
    tree = fixture(measure.BASE / "tree", expected)
    box, pinned, metadata = prepare(folder, compiler, previous, cohort)
    rows = [{name: sample(box, name, tree) for name in order} for order in orders()]
    if fixture(measure.BASE / "tree", expected) != tree or any(search.digest(p) != h for p, h in pinned.items()):
        raise ValueError("inputs or tools changed during replay")
    data = dict(acceptance="NOT_RUN", rounds=ROUNDS, warmup=paths.WARMUP, seed=measure.SEED,
                cpus=cpus, columns=COLUMNS, commands=COMMANDS, fixture=tree, samples=rows, **metadata)
    data["medians"], data["intervals"] = summarize(data)
    return data


def followups():
    """Keep follow-up studies separate from the 24-command table."""
    disk = json.loads(Path("bench/cli-disk.json").read_bytes())
    glob = json.loads(Path("bench/cli-suffix.json").read_bytes())
    cohort = json.loads(scorecard.FILES.read_bytes())
    for study, name, case, tool in ((disk, "usage", "apparent", "bdu"), (glob, "lfind", "suffix", "bfd")):
        if (study.get("fixture", study)["sha256"] != cohort["cases"][case]["sha256"]
                or study["sources"]["previous"] != cohort["sources"][name]
                or study["acceptance"] != "NOT_RUN" or study["warmup"] != paths.WARMUP
                or any(study["binaries"][k] != cohort["binaries"][k] for k in (tool, "measure"))):
            raise ValueError("different inputs for " + case)
    files = scorecard.checked(glob["samples"], ("SlopLang", "Blood", "Previous"), 30)
    usage = scorecard.checked(disk["samples"], COMMANDS, ROUNDS)
    if glob["rounds"] != 30 or disk["rounds"] != ROUNDS or usage != disk["medians"]:
        raise ValueError("changed follow-up samples")
    sheet = io.StringIO()
    writer = csv.writer(sheet, lineterminator="\n")
    writer.writerow(["workload", "program", "rounds", "median_ms", "median_cpu_ms",
                     "median_peak_rss_kib", "executable_bytes"])
    traversal = json.loads(Path("bench/cli-batches.json").read_bytes())
    if traversal["revision"] != listing.BATCH:
        raise ValueError("wrong traversal study")
    scores = listing.checked(traversal)
    if scores != traversal["medians"]:
        raise ValueError("changed traversal medians")
    studies = [("listing-" + key, row, traversal, "lfind", "bfd") for key, row in scores.items()]
    studies += [("suffix", files, glob, "lfind", "bfd"), ("apparent", usage, disk, "usage", "bdu")]
    for key, summary, study, ours, peer in studies:
        for name, result in summary.items():
            binary = {"SlopLang": ours, "Previous": "previous"}.get(name, peer)
            values = [format(x, ".12g") for x in result.values()]
            writer.writerow([key, name, study["rounds"], *values, study["binaries"][binary][1]])
    return {key: summary for key, summary, *_ in studies}, sheet.getvalue()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler", type=Path, default=Path("slop"))
    parser.add_argument("--previous", type=Path, help="pinned serial source for a shallow checkout")
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.output.exists():
        raise SystemExit("choose a fresh output file")
    with tempfile.TemporaryDirectory(dir="build") as work:
        report = collect(Path(work), args.compiler.resolve(), args.previous)
    with args.output.open("x") as out:
        json.dump(report, out, separators=(",", ":"))
        out.write("\n")
    for key, values in report["medians"].items():
        print(key, values)
