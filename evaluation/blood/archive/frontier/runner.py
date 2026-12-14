"""Paired whole-process comparison of the previous and current directory schedulers."""
import argparse
from contextlib import chdir
import gzip
from hashlib import sha256
import json
import os
from pathlib import Path
import random
import subprocess
import tempfile

from evaluation.stats import positive, require
from evaluation.stats.timings import ratios
from . import published as p, workers as w

REPORT = w.BENCH/"traversal-frontier.json"
PLAN = dict(scored=False, seed=158743, warmup=3, blocks=30)
SOURCES = {"baseline": w.ROOT_WALK, "candidate": p.ROOT/"utilities/lfind.kn"}
FLAGS = ["--io", "--workers", "--opt", "--no-solver"]
ARGS = ["-P", "tree", "-type", "f"]
TREES = ("library", "skew", "single", "balanced", "flat", "broad")


def inventory(tree):
    if tree == "library":
        yield from gzip.decompress(w.LIST.read_bytes()).decode().splitlines()
        return
    if tree == "flat":
        for i in range(16):
            for j in range(500):
                yield f"tree/p{i}/f{j}"
        return
    widths = {"skew":[64] + [1]*15, "single":[64], "balanced":[4]*16, "broad":[1]*64}
    for i, count in enumerate(widths[tree]):
        for j in range(count):
            for k in range(12):
                for f in range(4):
                    yield f"tree/p{i}/b{j}/d{k}/f{f}"


def schedule():
    rng = random.Random(PLAN["seed"])
    for i in range(-PLAN["warmup"], PLAN["blocks"]):
        for tree in rng.sample(TREES,len(TREES)):
            yield i, tree, rng.sample(list(SOURCES),2)


def header(initial=False):
    images = {}
    for side, source in SOURCES.items():
        archive, family = (w.SCAN, "scan") if side == "baseline" else (w.FRONTIER, "frontier")
        if initial and side == "candidate":
            archive, family, source = w.INITIAL_FRONTIER, "frontier-initial", w.INITIAL_WALK
        with archive.open("rb") as stream:
            h = json.loads(stream.readline())
        w.check_header(h, ordered=True, revision=family)
        images[side] = dict(source=p.digest(source), binary=h["binaries"]["lfind"],
                            compiler=h["inputs"]["kern"], bytes=h["sizes"]["lfind"])
    require(images["candidate"]["compiler"] == images["baseline"]["compiler"], "compiler changed")
    runner = ("38f5f724e07478a2c440c02b83663831818e34f6c015eeb9b96c12c441822dfd"
              if initial else p.digest(Path(__file__)))
    return dict(**PLAN, images=images, arguments=ARGS, flags=FLAGS, runner=runner,
                launcher=p.digest(p.HERE), inventory=p.digest(w.LIST))


def analyze(record, initial=False):
    require(record["plan"] == header(initial) and record["plan"]["scored"] is False, "changed study")
    expected = {tree:list(inventory(tree)) for tree in TREES}
    cells = {f"{t} / {metric}":[] for t in TREES for metric in ("wall_ms","cpu_ms")}
    for row, (i, tree, order) in zip(record["runs"], schedule(), strict=True):
        trials = row["trials"]
        require((row["block"],row["tree"],list(trials)) == (i,tree,order), "different schedule")
        for trial in trials.values():
            require(type(trial["exit"]) is int and trial["exit"] == 0, "walk failed")
            w.check_listing(expected[tree],trial["output"])
            positive(trial["wall_ns"])
            positive(trial["cpu_us"])
        if i>=0:
            for metric, raw, scale in (("wall_ms","wall_ns",1e6),("cpu_ms","cpu_us",1e3)):
                cells[f"{tree} / {metric}"].append(dict(block=str(i),first=order[0],
                    candidate_ok=True,baseline_ok=True,**{k:v[raw]/scale for k,v in trials.items()}))
    return ratios(cells, tuple(cells), core=False)


def compile_pair(folder, plan):
    binaries = {}
    for key, source in SOURCES.items():
        compiler = p.ROOT/"kern"
        require(p.digest(compiler) == plan["images"][key]["compiler"], "different compiler")
        binary = folder/key
        subprocess.run([compiler,"build",source,*FLAGS,"-o",binary],check=True,timeout=30)
        require(p.digest(binary) == plan["images"][key]["binary"], "different executable")
        binaries[key] = str(binary)
    return binaries


def collect(folder):
    plan = header()
    folders = {"library":p.WORK}
    require(p.fixture_files() == list(inventory("library")), "different corpus")
    for tree in TREES[1:]:
        folders[tree] = folder/tree
        for name in inventory(tree):
            path = folder/tree/name
            path.parent.mkdir(parents=True,exist_ok=True)
            path.touch(exist_ok=False)
    images = compile_pair(folder,plan)
    record = dict(plan=plan,runs=[],affinity=sorted(os.sched_getaffinity(0)),
                  kernel=os.uname().release, cpu=next(line.split(": ",1)[1]
                    for line in Path("/proc/cpuinfo").read_text().splitlines() if line.startswith("model name")))
    for i,tree,order in schedule():
        trials = {}
        with chdir(folders[tree]):
            for side in order:
                chunks = []
                result = p.run_once([images[side],*ARGS], chunks.append)
                output = b"".join(chunks)
                require(output.endswith(b"\n"), "incomplete record")
                names = sorted(output[:-1].split(b"\n"))
                result["output"] = [sha256(b"\n".join(names)).hexdigest(),len(names)]
                trials[side] = result
        record["runs"].append(dict(block=i,tree=tree,trials=trials))
    for side,path in images.items():
        require(p.digest(Path(path)) == plan["images"][side]["binary"], "image changed")
    record["estimates"] = analyze(record)
    return record


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--out", type=Path)
    mode.add_argument("--initial", action="store_true", help="replay the superseded error-path build")
    args = parser.parse_args()
    if args.out:
        with tempfile.TemporaryDirectory(dir=p.ROOT/"build") as tmp:
            data = collect(Path(tmp))
        with args.out.open("x") as out:
            print(json.dumps(data, indent=2, allow_nan=False), file=out)
    else:
        path = REPORT.with_name("traversal-frontier-initial.json") if args.initial else REPORT
        data = json.loads(path.read_bytes())
        require(analyze(data, args.initial)==data["estimates"], "changed estimates")
    for key,cell in data["estimates"]["cells"].items():
        print(key,cell["candidate"]["median"],cell["baseline"]["median"],
              round(cell["ratio"],3),*[round(x,3) for x in cell["simultaneous95"]])
