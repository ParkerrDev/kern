"""Measure the argument adapter on its own using paired fresh processes."""
import argparse
import json
import os
from pathlib import Path
import random
import subprocess
import tempfile

from evaluation.stats import positive, require
from evaluation.stats.timings import ratios
from . import focus
from .inputs import SRC, digest

SOURCE = SRC/"argument.kn"
REPORT = Path("bench/argument-scan.json")
SIZES = (8,64,256,4096)
SEED = 735301
ROUNDS = 30
TOOLS = {"candidate":"kern","baseline":"oldBuffer"}


# Freeze the two programs as well as their compilers. A digest-shaped
# replacement or swapped output must not pass the offline replay.
PROGRAMS = {
    "candidate": (1503, "1d5a3b298ccaa107f7e76d1d3975bc6026addf44df68073aeaca1770aa623237"),
    "baseline": (1362, "e736a3b934560a10141e3a0e219138419a7ec9b0eb408287d21049e8cc864c21"),
}


def schedule():
    rng = random.Random(SEED)
    for block in range(-2, ROUNDS):
        for size in rng.sample(SIZES, len(SIZES)):
            yield block, size, rng.sample(tuple(TOOLS), 2)


def fixture(size):
    arg = bytes(1+(i*113)%255 for i in range(size))
    return arg, str(size*32768).encode()+b"\n"+arg


def analyze(data):
    require(data["scored"] is False and data["seed"] == SEED and data["rounds"] == ROUNDS,
            "changed argument study")
    require(data["source"] == digest(SOURCE.read_bytes()), "argument source changed")
    require(data["distance"] == digest(focus.SCANS.read_bytes()), "different distance run")
    controls = json.loads(focus.SCANS.read_bytes())
    for key in ("model", "cpu", "launcher", "system"):
        require(data[key] == controls[key], "different measurement environment")
    require(set(data["images"]) == set(TOOLS), "incomplete adapter pair")
    for key, ref in TOOLS.items():
        image = data["images"][key]
        prior = controls["images"][ref]
        require(image["compiler"] == prior["compiler"], "changed compiler")
        require(image["command"] == [prior["command"][0], "build", str(SOURCE), "--io", "--opt"],
                "changed command")
        require((image["bytes"],image["binary"]) == PROGRAMS[key], "different adapter")
    cells = {str(size):[] for size in SIZES}
    for row, (block, size, order) in zip(data["runs"], schedule(), strict=True):
        require((row["block"],row["size"],list(row["trials"])) == (block,size,order), "changed schedule")
        arg, expected = fixture(size)
        require(row["arg"] == digest(arg), "different bytes")
        for trial in row["trials"].values():
            require(trial["output"] == digest(expected) and type(trial["status"]) is int and trial["status"] == 0, "bad adapter reply")
            for field in ("ms","cpu","rss"):
                positive(trial[field])
        if block >= 0:
            cells[str(size)].append(dict(block=str(block), first=order[0], candidate_ok=True,
                                         baseline_ok=True, **{k:v["ms"] for k,v in row["trials"].items()}))
    return ratios(cells, tuple(cells), core=False)


def collect(folder):
    run = json.loads(focus.SCANS.read_bytes())
    data = dict(scored=False, seed=SEED, rounds=ROUNDS, source=digest(SOURCE.read_bytes()),
                distance=digest(focus.SCANS.read_bytes()), images={}, runs=[], cpu=run["cpu"],
                system=os.uname().release)
    data["model"] = next(l.split(": ")[1] for l in Path("/proc/cpuinfo").read_text().splitlines()
                         if l.startswith("model name"))
    launcher = folder/"measure"
    subprocess.run(["cc","-O2","-Wall","-Werror",SRC/"measure.c","-o",launcher],check=True,timeout=20)
    data["launcher"] = digest(launcher.read_bytes())
    for key, ref in TOOLS.items():
        control = run["images"][ref]
        compiler = control["command"][0]
        binary = folder/key
        command = [compiler, "build", str(SOURCE), "--io", "--opt"]
        subprocess.run([*command, "-o", binary], check=True, timeout=10)
        data["images"][key] = dict(command=command, compiler=digest(Path(compiler).read_bytes()),
                                  binary=digest(binary.read_bytes()), bytes=binary.stat().st_size)
    os.sched_setaffinity(0, {data["cpu"]})
    for block, size, order in schedule():
        arg, expected = fixture(size)
        trials = {}
        for key in order:
            p = subprocess.run([launcher,folder/key,arg],capture_output=True,timeout=10,check=True)
            require(p.stdout == expected, "bad argument copy")
            ms, cpu, rss = p.stderr.split()
            trials[key] = dict(status=p.returncode, output=digest(p.stdout),
                               ms=float(ms), cpu=float(cpu), rss=int(rss))
        data["runs"].append(dict(block=block, size=size, arg=digest(arg), trials=trials))
    for key, image in data["images"].items():
        require(digest((folder/key).read_bytes()) == image["binary"], "changed executable")
    data["wall_ms"] = analyze(data)
    return data


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--out", type=Path)
    args = cli.parse_args()
    if args.out:
        with tempfile.TemporaryDirectory(dir="build") as tmp:
            record = collect(Path(tmp))
        with args.out.open("x") as dst:
            json.dump(record, dst, indent=2, allow_nan=False)
            dst.write("\n")
    else:
        record = json.loads(REPORT.read_bytes())
        require(record["wall_ms"] == analyze(record), "stale results")
    for size, row in record["wall_ms"]["cells"].items():
        print(size, *(row[key]["median"] for key in TOOLS),row["ratio"],row["simultaneous95"])
