"""Separate loop lowering from output buffering with identical edit-distance code."""
import argparse
import json
import os
from pathlib import Path
import platform
import random
import re
import subprocess
from typing import NamedTuple

from evaluation.stats import positive, require
from evaluation.stats.timings import rank, ratios
from .builds import rebuild
from .inputs import OUT, SRC, digest, expected, fetch
from .paired import FIXTURES, ROUNDS, WARMUP, schedule

SEED = 179173
FIRST_SCAN = Path("bench/distance-scan-initial.json")
SCANS = Path("bench/distance-scan.json")
INDUCTION = Path("bench/distance-induction.json")
STREAMS = Path("bench/distance-stream.json")
VECTORS = Path("bench/distance-vector.json")
OPTIMIZED = Path("bench/distance-optimized.json")
ROTATION = Path("bench/distance-rotation.json")
CALLS = Path("bench/distance-calls.json")
REGISTERS = Path("bench/distance-registers.json")
REPORT = Path("bench/distance-focus.json")
ARCHIVE = Path("bench/distance-words.json")


class Study(NamedTuple):
    directory: Path
    seed: int
    prior: str
    control: Path


LOOPS = Study(OUT/"focus", SEED, "build/kern-narrow", ARCHIVE)
REUSE = Study(OUT/"registers", 593471, "build/kern-mirror", REPORT)
SCAN = Study(OUT/"scan", 641043, "build/kern-stream", INDUCTION)
STREAM = Study(OUT/"stream", 910519, "build/kern-vector", VECTORS)
VECTOR = Study(OUT/"vector", 836519, "build/kern-scalar", OPTIMIZED)
PROFILE = Study(OUT/"optimized", 483953, "./kern", ROTATION)
ROTATE = Study(OUT/"rotation", 829183, "build/kern-head", CALLS)
CALLER = Study(OUT/"calls", 730331, "build/kern-leaf", REGISTERS)

SOURCES = {
    "kern": ("Kern buffered", SRC / "buffered.kn"),
    "direct": ("Kern direct", SRC / "blocks.kn"),
    "oldBuffer": ("Prior buffered", SRC / "buffered.kn"),
    "oldDirect": ("Prior direct", SRC / "blocks.kn"),
    "cWord": ("C (u64)", SRC / "blocks.c"),
    "rustWord": ("Rust (u64)", Path("bench/rust/src/bin/blocks.rs")),
}
PAIRS = [("kern", key) for key in tuple(SOURCES)[1:]] + [
    ("direct", "oldDirect"), ("oldBuffer", "oldDirect")]


def build_order(seed=SEED):
    rng = random.Random(seed + 1)
    for block in range(-WARMUP, ROUNDS):
        yield block, rng.sample(tuple(SOURCES), len(SOURCES))


def specs(study=LOOPS):
    import tiktoken
    from .run import commands
    enc = tiktoken.get_encoding("o200k_base")
    recipes = {key: spec for key, *spec in commands()}
    table = {}
    for key, (label, path) in SOURCES.items():
        _, files, build, run, version = recipes[{"cWord":"c","rustWord":"rust"}.get(key,"kern")]
        dest = str(study.directory / key)
        command = [str(path) if f == str(files[0]) else f.replace(run[0],dest) for f in build]
        if key.startswith("old"):
            command[0] = study.prior
        if path.suffix == ".kn" and (study in (VECTOR, STREAM, SCAN) or (study == PROFILE and not key.startswith("old"))):
            command.insert(command.index("-o"), "--opt")
        compiler = (digest(Path(command[0]).read_bytes()) if path.suffix == ".kn" else
                    subprocess.check_output(version,text=True,stderr=subprocess.STDOUT).splitlines()[0])
        table[key] = dict(name=label, path=dest, command=command, compiler=compiler,
                          source={str(path):digest(path.read_bytes())}, tokens=len(enc.encode(path.read_text())))
    return table


def check_images(data, previous, study=LOOPS):
    directory = study.directory
    control = json.loads(study.control.read_bytes()) if study.control != ARCHIVE else previous
    if study.control != ARCHIVE:
        require(data["control"] == digest(study.control.read_bytes()), "different control run")
    images = data["images"]
    require(tuple(images) == tuple(SOURCES), "missing program")
    for key, (name, path) in SOURCES.items():
        item = images[key]
        require(item["name"] == name and item["path"] == str(directory/key), "wrong program")
        require(item["source"] == {str(path):digest(path.read_bytes())}, "different source")
        require(re.fullmatch("[0-9a-f]{64}", item["binary"]), "invalid binary digest")
        positive(item["tokens"])
        positive(item["bytes"])
        if path.suffix == ".kn":
            require(re.fullmatch("[0-9a-f]{64}", item["compiler"]), "invalid compiler digest")
            prior = key.startswith("old")
            tool = study.prior if prior else "./kern"
            flags = ["--opt"] if study in (VECTOR, STREAM, SCAN) or (study == PROFILE and not prior) else []
            require(item["command"] == [tool, "build", str(path), "--io", *flags, "-o", item["path"]], "Kern flags")
            require(item["compiler"] == images["oldDirect" if prior else "direct"]["compiler"], "mixed compiler")
        else:
            old = previous["images"][key]
            args = [f.replace(old["path"],item["path"]) for f in old["command"]]
            require(item["command"] == args and item["compiler"] == old["version"], "peer toolchain")
        references = {"oldDirect": "direct" if study.control != ARCHIVE else "kern", "cWord":"cWord", "rustWord":"rustWord"}
        if study.control != ARCHIVE:
            references["oldBuffer"] = "kern"
        if key in references:
            old = control["images"][references[key]]
            require(all(old[k] == item[k] for k in ("source", "binary", "tokens", "bytes")),
                    "archived control changed")
    if study == PROFILE:
        require(images["direct"]["compiler"] == images["oldDirect"]["compiler"], "profile compiler mismatch")
    else:
        require(images["direct"]["compiler"] != images["oldDirect"]["compiler"], "identical compilers")
    if study in (VECTOR, STREAM, SCAN, PROFILE):
        for new, old in (("direct", "oldDirect"), ("kern", "oldBuffer")):
            require(images[new]["binary"] != images[old]["binary"], "unchanged profile image")
    require(images["kern"]["tokens"] == images["oldBuffer"]["tokens"], "buffer tokens")
    require(images["direct"]["tokens"] == images["oldDirect"]["tokens"], "direct tokens")


def analyze(data, study=LOOPS, *, measure="ms"):
    # Keep elapsed time primary. A separate CPU analysis uses the same
    # validated processes and pairing, including trials with long waits.
    require(measure in ("ms", "cpu"), "unsupported process time")
    seed = study.seed
    previous = json.loads(ARCHIVE.read_bytes())
    require(data["scored"] is False and (data["seed"],data["rounds"],data["warmup"]) ==
            (seed,ROUNDS,WARMUP), "scope changed")
    require(data["fixtures"] == previous["fixtures"] and data["launcher"] == previous["launcher"],
            "different inputs or launcher")
    check_images(data, previous, study)
    require(data["cpu"] in data["build_affinity"], "unavailable logical CPU")
    answers = {name:meta["output"] for name,meta in previous["fixtures"].items()}
    for (n,keys), block in zip(build_order(seed),data["builds"],strict=True):
        samples = block["trials"]
        require((block["block"], list(samples)) == (n,keys), "build order")
        for k, row in samples.items():
            image = data["images"][k]
            require(row["output"] == answers, "invalid rebuilt output")
            require((row["binary"], row["bytes"]) == (image["binary"],image["bytes"]), "different artifact")
            for metric in ("ms", "rss", "cpu"):
                positive(row[metric])
    cells = {f"{file} / {a} / {b}": [] for file in FIXTURES for a,b in PAIRS}
    plan = schedule(tuple(SOURCES), seed)
    for (n,file,keys), block in zip(plan,data["blocks"],strict=True):
        samples = block["trials"]
        require((block["block"],block["file"],list(samples)) == (n,file,keys), "process order")
        for row in samples.values():
            require(row["output"] == answers[file], "invalid output")
            for metric in ("ms","rss","cpu"):
                positive(row[metric])
        if n >= 0:
            for a,b in PAIRS:
                cells[f"{file} / {a} / {b}"].append(dict(block=str(n),candidate_ok=True,baseline_ok=True,
                    first="candidate" if keys.index(a)<keys.index(b) else "baseline",
                    candidate=samples[a][measure],baseline=samples[b][measure]))
    return ratios(cells,tuple(cells),core=False)


def build_ratios(data):
    pairs = {}
    for a,b in (("kern","oldBuffer"), ("direct","oldDirect"), ("kern","cWord"), ("kern","rustWord")):
        rows = []
        for block in data["builds"]:
            if block["block"] < 0:
                continue
            samples = block["trials"]
            order = list(samples)
            rows.append(dict(block=str(block["block"]),candidate_ok=True,baseline_ok=True,
                             first="candidate" if order.index(a)<order.index(b) else "baseline",
                             candidate=samples[a]["ms"],baseline=samples[b]["ms"]))
        pairs[f"{a} / {b}"] = rows
    return ratios(pairs, tuple(pairs), core=False)


# The archived experiment keeps the same trial keys and names as older runs.
# The public labels distinguish two profiles built by one compiler.
SCAN_LABELS = {"kern": "Kern scan", "oldBuffer": "Prior stream",
               "direct": "Scan direct", "oldDirect": "Prior direct"}
STREAM_LABELS = {"kern": "Kern stream", "oldBuffer": "Prior SIMD",
                 "direct": "Stream direct", "oldDirect": "Prior direct"}
VECTOR_LABELS = {"kern": "Kern SIMD", "oldBuffer": "Kern scalar",
                 "direct": "SIMD direct", "oldDirect": "Scalar direct"}
PROFILE_LABELS = {"kern": "Kern --opt", "oldBuffer": "Kern default",
                  "direct": "Opt direct", "oldDirect": "Default direct"}


def summarize(data, study=LOOPS):
    if study.control != ARCHIVE:
        require(build_ratios(data) == data["warm_ms"], "invalid warm estimates")
    require(analyze(data, study) == data["wall_ms"], "invalid paired estimates")
    result = dict(cases={}, model=data["model"], rounds=ROUNDS)
    for key, image in data["images"].items():
        row = {k:image[k] for k in ("name","tokens","bytes")}
        if study == SCAN:
            row["name"] = SCAN_LABELS.get(key, row["name"])
        if study == STREAM:
            row["name"] = STREAM_LABELS.get(key, row["name"])
        if study == VECTOR:
            row["name"] = VECTOR_LABELS.get(key, row["name"])
        if study == PROFILE:
            row["name"] = PROFILE_LABELS.get(key, row["name"])
        builds = [b["trials"][key] for b in data["builds"] if b["block"]>=0]
        for attr,m in (("build","ms"), ("buildCpu","cpu"), ("buildRss","rss")):
            row[attr] = rank(sorted(sample[m] for sample in builds),50)
        for size,file in zip(("large","small"),FIXTURES,strict=True):
            samples = [b["trials"][key] for b in data["blocks"] if b["file"]==file and b["block"]>=0]
            row[size] = {m:rank(sorted(s[m] for s in samples),50) for m in ("ms","cpu","rss")}
            meta = data["fixtures"][file]
            result[size] = dict(**meta,note=f'{meta["pairs"]:,} pairs  /  {ROUNDS} blocks  /  {data["model"].split()[-1]}')
        result["cases"][key] = row
    return result


def collect(cpu, study=LOOPS):
    seed = study.seed
    from .run import run_case
    study.directory.mkdir(parents=True, exist_ok=True)
    subprocess.run(["cc","-O2","-Wall","-Werror",SRC/"measure.c","-o",OUT/"measure"],check=True)
    archive = json.loads(ARCHIVE.read_bytes())
    images = specs(study)
    model = next(s.split(": ")[1] for s in Path("/proc/cpuinfo").read_text().splitlines()
                 if s.startswith("model name"))
    data = dict(scored=False,seed=seed,rounds=ROUNDS,warmup=WARMUP,cpu=cpu,model=model,
                system=platform.release(),build_affinity=sorted(os.sched_getaffinity(0)),
                launcher=digest((OUT/"measure").read_bytes()),fixtures=archive["fixtures"],
                images=images,builds=[],blocks=[])
    if study.control != ARCHIVE:
        data["control"] = digest(study.control.read_bytes())
    fixtures = {}
    for name in FIXTURES:
        words = fetch(name).split()
        answer = expected(words)
        require(digest(answer) == archive["fixtures"][name]["output"], "oracle changed")
        fixtures[name] = words,answer
    for n, order in build_order(seed):
        trials = {k:rebuild(images[k],fixtures) for k in order}
        data["builds"].append(dict(block=n,trials=trials))
        print("build",n,flush=True)
    require(images == specs(study), "input changed")
    for item in images.values():
        binary = Path(item["path"]).read_bytes()
        item.update(binary=digest(binary),bytes=len(binary))
    check_images(data, archive, study)
    os.sched_setaffinity(0,{cpu})
    for n, file, order in schedule(tuple(SOURCES),seed):
        words,answer = fixtures[file]
        trials = {k:dict(**run_case([images[k]["path"]],words,answer),output=digest(answer)) for k in order}
        data["blocks"].append(dict(block=n,file=file,trials=trials))
        print("run",n,file,flush=True)
    for item in images.values():
        require(digest(Path(item["path"]).read_bytes()) == item["binary"], "changed image")
    data["wall_ms"] = analyze(data, study)
    if study.control != ARCHIVE:
        data["warm_ms"] = build_ratios(data)
    return data


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cpu", type=int, default=min(os.sched_getaffinity(0)))
    parser.add_argument("--out", type=Path)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--registers", dest="study", action="store_const", const=REUSE,
                       help="use the prior write-through compiler as control")
    group.add_argument("--calls", dest="study", action="store_const", const=CALLER,
                       help="use the prior leaf-only compiler as control")
    group.add_argument("--rotation", dest="study", action="store_const", const=ROTATE,
                       help="use the prior compiler with top-tested loops as control")
    group.add_argument("--optimized", dest="study", action="store_const", const=PROFILE,
                       help="compare the optimized and default profiles of the same compiler")
    group.add_argument("--scan", dest="study", action="store_const", const=SCAN,
                       help="compare vector argument scanning and compact doubles to the previous loop backend")
    group.add_argument("--stream", dest="study", action="store_const", const=STREAM,
                       help="compare optimized shifts and loop versioning with the previous SIMD backend")
    group.add_argument("--vector", dest="study", action="store_const", const=VECTOR,
                       help="compare checked SIMD loops with scalar optimized code")
    parser.set_defaults(study=LOOPS)
    args = parser.parse_args()
    target = args.out or Path(f"build/distance-{args.study.directory.name}.json")
    if target.resolve() in {p.resolve() for p in (SCANS, FIRST_SCAN, INDUCTION, STREAMS, VECTORS, OPTIMIZED, ROTATION, CALLS, REGISTERS, REPORT, ARCHIVE)}:
        parser.error("choose an output outside the reference archives")
    target.write_text(json.dumps(collect(args.cpu, args.study),indent=2,allow_nan=False)+"\n")
