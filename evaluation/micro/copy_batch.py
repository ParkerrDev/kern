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


# Each entry pairs the low offset with the distance between the ranges.
SHIFTS = {
    "groups": ((195, 203, 218, 227, 247, 259, 299, 343, 397, 455, 493, 537, 568),
               ((13, 127), (10, 128), (16, 129), (27, 147), (3, 181), (12, 189))),
    "shifts": ((73, 144, 233, 373, 472, 513, 606, 806, 1477, 2189, 3711, 8051, 8191),
               ((5, 1), (0, 7), (15, 16), (2, 31), (16, 32), (0, 63))),
    "boundaries": ((157, 166, 177, 187, 190, 193, 211, 238, 263, 386, 575, 588, 695),
                   ((1, 8), (19, 29), (5, 32), (12, 60), (4, 96), (9, 145))),
    "offsets": ((252, 342, 366, 446, 462, 465, 481, 577, 583, 660, 669, 734, 747),
                ((23, 17), (29, 37), (1, 64), (14, 85), (11, 160), (6, 224))),
    "lanes": ((319, 321, 351, 383, 419, 448, 497, 544, 573, 640, 663, 721, 756),
              ((0, 32), (9, 64), (17, 96), (31, 128), (7, 33), (3, 127))),
}


# Exercise the same short copies with persistent and reset dispatch state.
# Distances can exceed the length, including both orders of disjoint spans.
SHORT = ((6, 11, 23, 39, 57, 77, 93, 119, 132, 158, 201, 237, 250),
         ((5, 3), (11, 23), (13, 78), (28, 153), (17, 263), (2, 511)))
FAMILIES = ("standard", *SHIFTS, "short", "bursts")


def layout(family):
    if family == "standard":
        return SIZES, KINDS, FLAGS
    require(family in FAMILIES, "unknown copy family")
    sizes, shifts = SHIFTS.get(family, SHORT)
    pairs = [(pad, pad+gap) for pad, gap in shifts]
    pairs += [(d, s) for s, d in pairs]
    names = tuple(("up" if d>s else "down")+str(abs(d-s)) for s, d in pairs)
    starts, ends = zip(*pairs)
    flags = ("-DSOURCES="+",".join(map(str, starts)), "-DDESTINATIONS="+",".join(map(str, ends)),
             "-DMARGIN="+str(max(starts)))
    burst = ("-DCOPY_BURST=8",) if family=="bursts" else ()
    return sizes, names, FLAGS+burst+flags


def schedule(seed, family="standard"):
    sizes, kinds, _ = layout(family)
    rng = random.Random(seed)
    cases = list(itertools.product(sizes, range(len(kinds))))
    orders = list(itertools.permutations(range(len(PROGRAMS))))
    by_case = {}
    for case in cases:
        by_case[case] = rng.sample(orders, WARMUPS) + rng.sample(orders*(BLOCKS//6), BLOCKS)
    for block in range(WARMUPS+BLOCKS):
        for n, kind in rng.sample(cases, len(cases)):
            yield block, n, kind, by_case[n, kind][block]


# Retained process images and the exact copy helpers in those images.
CONTROLS = {
    "1f7d9df": ("b8eeb6dcca1521d443f12e6d129ebea659e7eb43de5dd7a5e29185b1514d6375",
                "176063f52393534ad6da1a3ecf0dec123005e083018b4b282d7b1aa6f1413ae3"),
    "fbcb60e": ("9e84e6743bf535f77dfd90d15ac4af06ca48ccea054d98af939823a4f9306c88",
                "af597d5df4e45ca8309faf40c0220d550cefa8d736aafc5ce5c9b2e2a1778f07"),
    "f33782d": ("1e4efcda10944e43b9a092085e6b2ccd03202073530ebd2661bb6e9dcd81201c",
                "4751338097269db36c0714e8fee35697eba842400f2de447c1b909409e0a89fa"),
    "bfb2988": ("309ac7cb36026c1d38580a042519c74d4276f9071fec62659311e2d4f6ad4124",
                "135e48fa114b58017014b064940f94cbb26afdbc704d1ffca89ab216208add83"),
    "9f24799": ("2871ace92c48ed36052613ba280221ef3472314bc8c41bece78a8f4b0e00df15",
                "2975fad84f5f26b4ad06d3f705dc98ebf3aee349935a482323c9687d168f739a"),
}


def plan(seed, control="edges", family="standard", offset=0):
    require(type(offset) is int and 0<=offset<64, "invalid code offset")
    sizes, kinds, flags = layout(family)
    require(control=="edges" or control in CONTROLS, "unknown copy control")
    sources = ("copy_batch.py", "copy_batch.c", "history/edges-images.json",
               "images.py", "../stats/timings.py", "../../native/task/runtime.s")
    return dict(seed=seed, control=control, warmups=WARMUPS, blocks=BLOCKS,
                family=family, offset=offset, sizes=list(sizes), kinds=list(kinds),
                programs=list(PROGRAMS), flags=list(flags),
                sources={s: digest((ROOT/s).read_bytes()) for s in sources})


def extract(work, source, name, image):
    text = (source/"native/task/runtime.s").read_text()
    region = text[text.index("tx_copybytes:"):text.index("tx_copybytes_end:")]
    # Archived runtimes inline the range checks. Newer ones share the
    # macro with copyrows, whose instructions must stay out of this image.
    if ".macro copy_spans" in text:
        start = text.index(".macro copy_spans")
        region = text[start:text.index(".endm", start)] + ".endm\n" + region
    (work/"copy.s").write_text(".intel_syntax noprefix\n.text\n"+region)
    subprocess.run(["as", "--64", "copy.s", "-o", "copy.o"], cwd=work, check=True, timeout=15)
    # The adapter embeds raw .text. No linker will resolve absent labels.
    missing = subprocess.check_output(["nm", "-u", "copy.o"], cwd=work, timeout=15)
    require(not missing, "undefined symbol in copy helper")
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


def build(folder, prior=None, family="standard", offset=0):
    _, _, flags = layout(family)
    require(type(offset) is int and 0<=offset<64, "invalid code offset")
    control, previous_code = ("edges", archived(folder)) if prior is None else retained(folder, prior)
    assembly = [".intel_syntax noprefix", ".text"]
    current = images.build(folder, "process", "Kern").read_bytes()
    current_code = extract(folder, PROJECT, "current_copy", current)
    require(previous_code!=current_code, "identical helpers")
    for name in ("current_copy", "previous_copy"):
        assembly += [".p2align 6", f".fill {offset},1,0x90", ".global "+name, name+":", "mov r10,[rsp+8]",
                     f"lea r11,[rip+{name}_hint]", f'.incbin "{name}.bin"']
    if family=="bursts":
        assembly.append(".global current_copy_hint,previous_copy_hint")
    assembly += [".bss", ".balign 8", "current_copy_hint: .quad 0", "previous_copy_hint: .quad 0"]
    (folder/"helpers.s").write_text("\n".join(assembly)+"\n")
    # Give the object a stable name in the executable's local symbol table.
    subprocess.run(["as", "--64", "helpers.s", "-o", "helpers.o"], cwd=folder, check=True, timeout=15)
    subprocess.run(["clang", *flags, ROOT/"copy_batch.c", "helpers.o", "-o", "batch"],
                   cwd=folder, check=True, timeout=30)
    symbols = subprocess.check_output(["nm", "batch"], cwd=folder, text=True, timeout=15)
    binary = (folder/"batch").read_bytes()
    for name, code in (("current_copy", current_code), ("previous_copy", previous_code)):
        positions = [int(row.split()[0], 16)%64 for row in symbols.splitlines() if row.endswith(" T "+name)]
        require(positions==[offset] and binary.count(code)==1, "wrong copy helper or placement")
    return control


def identity(folder):
    names = ("helpers.s", "current_copy.bin", "previous_copy.bin", "batch",
             "process/Kern/program", "previous/process/Kern/program")
    return {name: digest((folder/name).read_bytes()) for name in names}


def collect(folder, cpu, seed, prior=None, family="standard", offset=0):
    require(cpu in os.sched_getaffinity(0), "CPU outside affinity")
    folder.mkdir(parents=True)
    control = build(folder, prior, family, offset)
    spec = plan(seed, control, family, offset)
    builds = identity(folder)
    data = "".join(f"{b} {n} {k} {i}\n" for b, n, k, order in schedule(seed, family) for i in order)
    tools = {t: digest(Path(shutil.which(t)).read_bytes()) for t in ("clang", "as", "ld", "objcopy", "nm")}
    with Capture(folder/"host.json", exclude=[cpu]) as capture:
        os.sched_setaffinity(0, {cpu})
        capture.metadata.update(plan=spec, images=builds, tools=tools, host=compare.host())
        with capture.trial("copy", "batch", 0):
            run = subprocess.run([folder/"batch"], input=data.encode(), capture_output=True,
                                 check=True, timeout=180)
        require(not run.stderr and builds==identity(folder) and spec==plan(seed, control, family, offset), "changed batch")
        (folder/"samples.txt").write_bytes(run.stdout)
        capture.metadata["samples"] = digest(run.stdout)


def pairs(seed, lines, family="standard"):
    _, kinds, _ = layout(family)
    rows = iter(lines)
    cells = {}
    for block, n, kind, order in schedule(seed, family):
        elapsed = {}
        count = 4096 if family=="bursts" else (524288 if n<4096 else 4194304)//n
        for i in order:
            row = list(map(int, next(rows, b"").split()))
            require(len(row)==6 and row[:5]==[block,n,kind,i,count] and row[-1]>0,
                    "invalid or missing batch")
            elapsed[i] = row[-1]/count
        if block>=WARMUPS:
            for peer in (1, 2):
                key = f"{n}/{kinds[kind]}/{PROGRAMS[peer]}"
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
    family, offset = meta["plan"]["family"], meta["plan"]["offset"]
    sizes, kinds, _ = layout(family)
    if control!="edges":
        image = (folder/"previous/process/Kern/program").read_bytes()
        code = (folder/"previous_copy.bin").read_bytes()
        require(retained_name(image, code)==control, "changed control")
    require(meta["plan"]==plan(seed, control, family, offset) and meta["images"]==identity(folder)
            and meta["samples"]==digest(raw), "changed inputs or results")
    expected = [f"{n}/{k}/{p}" for n in sizes for k in kinds for p in PROGRAMS[1:]]
    return dict(**MARKERS, host_sha256=digest((folder/"host.json").read_bytes()),
                risks=record["risks"], gaps=record["gaps"], units="ns/call",
                **ratios(pairs(seed, raw.splitlines(), family), expected, core=False))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--out", type=Path)
    action.add_argument("--replay", type=Path)
    parser.add_argument("--cpu", type=int)
    parser.add_argument("--previous", type=Path, help="retained copy batch for "+", ".join(CONTROLS))
    parser.add_argument("--family", choices=FAMILIES)
    parser.add_argument("--offset", type=int, help="adapter entry offset modulo 64")
    parser.add_argument("--seed", type=int, default=20261214)
    args = parser.parse_args()
    if args.out:
        if args.cpu is None:
            parser.error("collection requires --cpu")
        collect(args.out, args.cpu, args.seed, args.previous, args.family or "standard", args.offset or 0)
    elif args.previous or args.family or args.offset is not None:
        parser.error("replay uses the recorded control, family and offset")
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
