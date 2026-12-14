"""Local wall-time comparison of the two Kern lowerings and all compiled race entries."""
import argparse
import json
import os
import platform
import random
import subprocess
from pathlib import Path

from evaluation.stats import positive, require
from evaluation.stats.timings import ratios
from .inputs import OUT, SRC, digest, expected, fetch

FIXTURES = ("input.txt", "levenshtein-words.txt")
PEERS = ("frame", "c", "objc", "asm", "rust", "swift", "go", "zig", "bunexe", "clever", "mk", "scalar")
VARIANTS = ("kern", *PEERS)
SEED = 137927
ROUNDS = 30
WARMUP = 2


WORD_SOURCES = {
    "kern": ("Kern", SRC/"blocks.kn"),
    "cWord": ("C (u64)", SRC/"blocks.c"),
    "rustWord": ("Rust (u64)", Path("bench/rust/src/bin/blocks.rs")),
}
WORD_VARIANTS = (*WORD_SOURCES, "rowKern", *PEERS[1:])
WORD_SEED = 147819


def schedule(variants=VARIANTS, seed=SEED):
    rng = random.Random(seed)
    for block in range(-WARMUP, ROUNDS):
        for file in rng.sample(FIXTURES, len(FIXTURES)):
            yield block, file, rng.sample(variants, len(variants))


def analyze(report, words=False):
    variants, seed = (WORD_VARIANTS, WORD_SEED) if words else (VARIANTS, SEED)
    peers = variants[1:]
    archive = json.loads(Path("bench/distance.json").read_bytes())
    require(report["fixtures"] == archive["fixtures"], "fixture or answer changed")
    require((report["seed"], report["warmup"], report["rounds"]) == (seed, WARMUP, ROUNDS),
            "different comparison plan")
    require(report["scored"] is False and tuple(report["images"]) == variants, "scope changed")
    for name, image in report["images"].items():
        if words and name in WORD_SOURCES:
            label, path = WORD_SOURCES[name]
            require(image["source"] == {str(path):digest(path.read_bytes())} and image["label"] == label,
                    f"changed word source {name}")
            positive(image["tokens"])
        else:
            key = "kern" if name in {"frame", "rowKern"} else name
            require(image["source"] == archive["cases"][key]["source"], f"changed source {name}")
    cells = {f"{file} / {peer}": [] for file in FIXTURES for peer in peers}
    for (block, file, order), row in zip(schedule(variants, seed), report["blocks"], strict=True):
        trials = row["trials"]
        require((row["block"], row["file"], list(trials)) == (block, file, order), "schedule changed")
        for sample in trials.values():
            require(sample["output"] == archive["fixtures"][file]["output"], "incorrect output")
            for key in ("ms", "cpu", "rss"):
                positive(sample[key])
        if block >= 0:
            for peer in peers:
                cells[f"{file} / {peer}"].append(dict(
                    block=str(block), first="candidate" if order.index("kern") < order.index(peer) else "baseline",
                    candidate=trials["kern"]["ms"], baseline=trials[peer]["ms"],
                    candidate_ok=True, baseline_ok=True))
    return ratios(cells, tuple(cells), core=False)


def image_specs(dest, words):
    from .run import commands, prepare
    prepare()
    dest.mkdir(exist_ok=True)
    specs = {k: spec for k, *spec in commands()}
    images = {}
    variants = WORD_VARIANTS if words else VARIANTS
    for name in variants:
        program = str(dest/name)
        key = {"frame":"kern","rowKern":"kern","cWord":"c","rustWord":"rust"}.get(name,name)
        label, files, build, run, probe = specs[key]
        cmd = [arg.replace(run[0], program) for arg in build]
        if words and name in WORD_SOURCES:
            label, path = WORD_SOURCES[name]
            cmd = [str(path) if arg == str(files[0]) else arg for arg in cmd]
            files = [path]
        if name == "rowKern":
            label = "Kern (row)"
        if name == "frame":
            label, cmd[0] = "Kern (frame)", "build/kern-frame"
        version = (digest(Path(cmd[0]).read_bytes()) if key == "kern" else
                   subprocess.check_output(probe, text=True, stderr=subprocess.STDOUT).splitlines()[0])
        images[name] = dict(label=label, version=version, command=cmd, path=program,
                            source={str(p): digest(p.read_bytes()) for p in files})
        if words and name in WORD_SOURCES:
            import tiktoken
            images[name]["tokens"] = len(tiktoken.get_encoding("o200k_base").encode(path.read_text()))
    return images


def compile_images(words=False):
    from .run import build_case
    images = image_specs(OUT / ("words" if words else "loops"), words)
    for image in images.values():
        build_case(image["command"], image["path"])
        raw = Path(image["path"]).read_bytes()
        image.update(binary=digest(raw), bytes=len(raw))
    return images


def collect(cpu, word_run=False):
    from .run import run_case
    images = compile_images(word_run)
    variants, seed = (WORD_VARIANTS, WORD_SEED) if word_run else (VARIANTS, SEED)
    fixtures = json.loads(Path("bench/distance.json").read_bytes())["fixtures"]
    answers = {}
    for file in FIXTURES:
        words = fetch(file).split()
        answer = expected(words)
        require(digest(answer) == fixtures[file]["output"], "oracle mismatch")
        if word_run:
            # A second algorithm checks the complete output before timing.
            run_case([images["rowKern"]["path"]], words, answer)
        answers[file] = words, answer
    model = next(s.split(": ")[1] for s in Path("/proc/cpuinfo").read_text().splitlines()
                 if s.startswith("model name"))
    os.sched_setaffinity(0, {cpu})
    blocks = []
    for block, file, order in schedule(variants, seed):
        words, answer = answers[file]
        trials = {}
        for key in order:
            # run_case rejects any nonzero status or byte mismatch before returning.
            trials[key] = dict(**run_case([images[key]["path"]], words, answer), output=digest(answer))
        blocks.append(dict(block=block, file=file, trials=trials))
        print(block, file, flush=True)
    for image in images.values():
        require(digest(Path(image["path"]).read_bytes()) == image["binary"], "executable changed")
    report = dict(scored=False, seed=seed, warmup=WARMUP, rounds=ROUNDS, cpu=cpu, model=model,
                  system=platform.release(), launcher=digest((OUT/"measure").read_bytes()),
                  fixtures=fixtures, images=images, blocks=blocks)
    report["wall_ms"] = analyze(report, word_run)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cpu", type=int, default=min(os.sched_getaffinity(0)))
    parser.add_argument("--words", action="store_true", help="also compare the three 64-bit programs")
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    out = args.out or Path("build/distance-words.json" if args.words else "build/distance-loops.json")
    out.write_text(json.dumps(collect(args.cpu,args.words), indent=2, allow_nan=False)+"\n")
