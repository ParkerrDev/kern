"""Compare checked x86-64 copies on reused buffers. Local development data only."""
import argparse
import itertools
import json
import os
from pathlib import Path
import random
import shutil
import subprocess
import tempfile

from . import ROOT, compare, digest, images
from .candidate import MARKERS, PROJECT
from ..builds import prior_compiler
from ..contract import require
from ..observe import Capture, write_report
from ..observe.report import audit
from ..stats.timings import ratios

SIZES = (79, 95, 125, 128, 129, 169, 196, 249, 256, 257, 311, 398, 499, 512, 535,
         625, 767, 768, 769, 945, 1013, 1023, 1024, 1025, 1137, 2023, 2082, 4095,
         4096, 4101, 4501, 65536, 131072, 524288, 1048576)
KINDS = ("separate", "unaligned", "right4", "left4")
PROGRAMS = ("Kern", "Previous", "libc")
WARMUPS, BLOCKS = 6, 60
FLAGS = ("-std=c17", "-O3", "-Werror", "-Wall", "-Wextra", "-fno-builtin-memmove",
         "-Wl,-z,noexecstack")


def schedule(seed):
    rng = random.Random(seed)
    cases = list(itertools.product(SIZES, range(len(KINDS))))
    orders = list(itertools.permutations(range(len(PROGRAMS))))
    by_case = {}
    for case in cases:
        by_case[case] = rng.sample(orders, WARMUPS) + rng.sample(orders*(BLOCKS//6), BLOCKS)
    for block in range(WARMUPS+BLOCKS):
        for n, kind in rng.sample(cases, len(cases)):
            yield block, n, kind, by_case[n, kind][block]


# Retained process images and the exact copy helpers in those images.
CONTROLS = {
    "f33782d": ("1e4efcda10944e43b9a092085e6b2ccd03202073530ebd2661bb6e9dcd81201c",
                "4751338097269db36c0714e8fee35697eba842400f2de447c1b909409e0a89fa"),
    "bfb2988": ("309ac7cb36026c1d38580a042519c74d4276f9071fec62659311e2d4f6ad4124",
                "135e48fa114b58017014b064940f94cbb26afdbc704d1ffca89ab216208add83"),
}


def plan(seed, control="edges"):
    require(control=="edges" or control in CONTROLS, "unknown copy control")
    sources = ("copy_batch.py", "copy_batch.c", "history/edges-images.json",
               "images.py", "../stats/timings.py", "../../native/task/runtime.s")
    return dict(seed=seed, control=control, warmups=WARMUPS, blocks=BLOCKS, sizes=list(SIZES), kinds=list(KINDS),
                programs=list(PROGRAMS), flags=list(FLAGS),
                sources={s: digest((ROOT/s).read_bytes()) for s in sources})


def extract(work, source, name, image):
    text = (source/"native/task/runtime.s").read_text()
    region = text[text.index("tx_copybytes:"):text.index("tx_copybytes_end:")]
    (work/"copy.s").write_text(".intel_syntax noprefix\n.text\n"+region)
    subprocess.run(["as", "--64", "copy.s", "-o", "copy.o"], cwd=work, check=True, timeout=15)
    subprocess.run(["objcopy", "-O", "binary", "-j", ".text", "copy.o", name+".bin"],
                   cwd=work, check=True, timeout=15)
    code = (work/(name+".bin")).read_bytes()
    require(len(code)>64 and image.count(code)==1, "copy helper missing or repeated")
    return code


def archived(folder):
    pins = json.loads((ROOT/"history/edges-images.json").read_bytes())
    old = folder/"previous"
    compiler = folder/"kern-cross"
    prior_compiler.build(compiler, cross=True, edges=True)
    with tempfile.TemporaryDirectory() as tmp:
        prior_compiler.restore(Path(tmp), edges=True)
        previous = images.build(old, "process", "Kern", compiler=compiler).read_bytes()
        require(digest(previous)==pins["images"]["process"]["Kern"]["sha256"], "wrong control")
        return extract(folder, Path(tmp), "previous_copy", previous)


def retained_name(image, code):
    pair = digest(image), digest(code)
    matches = [key for key, pins in CONTROLS.items() if pins==pair]
    require(len(matches)==1 and image.count(code)==1, "wrong retained control")
    return matches[0]


def retained(folder, prior):
    image = (prior/"process/Kern/program").read_bytes()
    code = (prior/"current_copy.bin").read_bytes()
    control = retained_name(image, code)
    path = folder/"previous/process/Kern/program"
    path.parent.mkdir(parents=True)
    path.write_bytes(image)
    (folder/"previous_copy.bin").write_bytes(code)
    return control, code


def build(folder, prior=None):
    control, previous_code = ("edges", archived(folder)) if prior is None else retained(folder, prior)
    assembly = [".intel_syntax noprefix", ".text"]
    current = images.build(folder, "process", "Kern").read_bytes()
    current_code = extract(folder, PROJECT, "current_copy", current)
    require(previous_code!=current_code, "identical helpers")
    for name in ("current_copy", "previous_copy"):
        assembly += [".p2align 6", ".global "+name, name+":", "mov r10,[rsp+8]",
                     f"lea r11,[rip+{name}_hint]", f'.incbin "{name}.bin"']
    assembly += [".bss", ".balign 8", "current_copy_hint: .quad 0", "previous_copy_hint: .quad 0"]
    (folder/"helpers.s").write_text("\n".join(assembly)+"\n")
    # Give the object a stable name in the executable's local symbol table.
    subprocess.run(["as", "--64", "helpers.s", "-o", "helpers.o"], cwd=folder, check=True, timeout=15)
    subprocess.run(["clang", *FLAGS, ROOT/"copy_batch.c", "helpers.o", "-o", "batch"],
                   cwd=folder, check=True, timeout=30)
    return control


def identity(folder):
    names = ("helpers.s", "current_copy.bin", "previous_copy.bin", "batch",
             "process/Kern/program", "previous/process/Kern/program")
    return {name: digest((folder/name).read_bytes()) for name in names}


def collect(folder, cpu, seed, prior=None):
    require(cpu in os.sched_getaffinity(0), "CPU outside affinity")
    folder.mkdir(parents=True)
    control = build(folder, prior)
    spec = plan(seed, control)
    builds = identity(folder)
    data = "".join(f"{b} {n} {k} {i}\n" for b, n, k, order in schedule(seed) for i in order)
    tools = {t: digest(Path(shutil.which(t)).read_bytes()) for t in ("clang", "as", "ld", "objcopy")}
    with Capture(folder/"host.json", exclude=[cpu]) as capture:
        os.sched_setaffinity(0, {cpu})
        capture.metadata.update(plan=spec, images=builds, tools=tools, host=compare.host())
        with capture.trial("copy", "batch", 0):
            run = subprocess.run([folder/"batch"], input=data.encode(), capture_output=True,
                                 check=True, timeout=180)
        require(not run.stderr and builds==identity(folder) and spec==plan(seed, control), "changed batch")
        (folder/"samples.txt").write_bytes(run.stdout)
        capture.metadata["samples"] = digest(run.stdout)


def pairs(seed, lines):
    rows = iter(lines)
    cells = {}
    for block, n, kind, order in schedule(seed):
        elapsed = {}
        count = (524288 if n<4096 else 4194304)//n
        for i in order:
            row = list(map(int, next(rows, b"").split()))
            require(len(row)==6 and row[:5]==[block,n,kind,i,count] and row[-1]>0,
                    "invalid or missing batch")
            elapsed[i] = row[-1]/count
        if block>=WARMUPS:
            for peer in (1, 2):
                key = f"{n}/{KINDS[kind]}/{PROGRAMS[peer]}"
                first = "candidate" if order.index(0)<order.index(peer) else "baseline"
                cells.setdefault(key, []).append(dict(block=str(block-WARMUPS), first=first,
                    candidate=elapsed[0], baseline=elapsed[peer], candidate_ok=True, baseline_ok=True))
    require(next(rows, None) is None, "extra batch")
    return cells


def summarize(folder):
    record = audit(folder/"host.json")
    meta = record["metadata"]
    seed = meta["plan"]["seed"]
    raw = (folder/"samples.txt").read_bytes()
    host = meta["host"]
    require(len(record["trials"])==1 and record["trials"][0]["completed"], "incomplete batch")
    require(record["window"]["completed"] and host["machine"]=="x86_64" and host["os"]=="Linux"
            and len(host["affinity"])==1 and host["affinity"]==record["observer"]["target_cpus"],
            "wrong platform or incomplete capture")
    control = meta["plan"]["control"]
    if control!="edges":
        image = (folder/"previous/process/Kern/program").read_bytes()
        code = (folder/"previous_copy.bin").read_bytes()
        require(retained_name(image, code)==control, "changed control")
    require(meta["plan"]==plan(seed, control) and meta["images"]==identity(folder)
            and meta["samples"]==digest(raw), "changed inputs or results")
    expected = [f"{n}/{k}/{p}" for n in SIZES for k in KINDS for p in PROGRAMS[1:]]
    return dict(**MARKERS, host_sha256=digest((folder/"host.json").read_bytes()),
                risks=record["risks"], gaps=record["gaps"], units="ns/call",
                **ratios(pairs(seed, raw.splitlines()), expected, core=False))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--out", type=Path)
    action.add_argument("--replay", type=Path)
    parser.add_argument("--cpu", type=int)
    parser.add_argument("--previous", type=Path, help="retained copy batch for f33782d, bfb2988")
    parser.add_argument("--seed", type=int, default=20261214)
    args = parser.parse_args()
    if args.out:
        if args.cpu is None:
            parser.error("collection requires --cpu")
        collect(args.out, args.cpu, args.seed, args.previous)
    elif args.previous:
        parser.error("--previous is only used for collection")
    folder = args.out or args.replay
    report = summarize(folder)
    path = folder/"intervals.json"
    if args.out:
        write_report(path, report)
    else:
        require(report==json.loads(path.read_bytes()), "changed intervals")
    print(f"{report['family_size']} paired comparisons, unscored. See {path}")


if __name__=="__main__":
    main()
