"""Compare x86-64 high-word arithmetic with the prior compiler and unchanged peers."""
import argparse
from contextlib import contextmanager
from itertools import product
import json
from pathlib import Path
import subprocess
import tempfile
from unittest.mock import patch

from . import ROOT, canonical, digest, images, map_quads, map_scalar, map_writer as writer, writer_results
from .map_scalar import sources
from ..contract import require

ARCHIVE = ROOT/"history/high_math"
BASE = "e814a658ffcdde2959ecaf4e4377405853ec1ae46ad8bcc843bdbb09832f870f"
TARGET = "01510ed8c44dc125fbcad8cdeaac472e6c773a34c6c158322046efd663fd0660"
CHANGES = ("src/task_expr.s","src/task_registers.s")
GROUPS = {
    "scalar":(("Slop","Prior","Check","Clang"),(88112311,89358907)),
    "peers":(("Slop","Check","GCC","Rust"),(91531267,93700801)),
}
PEERS,NAMES,BUILDS = map_quads.PEERS,map_quads.NAMES,map_quads.BUILDS
TOOLS = writer.TOOLS
BLOCKS = 48
cases = map_quads.cases
MODULES = ("high_math.py","map_quads.py","map_near.py","map_spans.py","map_writer.py",
           "map_scalar.py","map_stride.py","map_paths.py","bulk.py","scalar_slots.py",
           "two_fields.py","measure.py","images.py","bounded_replay.py")


def check_programs(programs):
    old = json.loads((map_quads.ARCHIVE/"programs.json").read_bytes())["inputs"]["programs"]
    require(programs.keys()=={m+"/"+n for m in images.MODES for n in NAMES},"unexpected program")
    for mode in images.MODES:
        p = mode+"/"
        for peer in PEERS:
            require(programs[p+peer]==old[p+peer],"changed peer")
        before,after = programs[p+"Prior"],programs[p+"Slop"]
        require(before==old[p+"Slop"] and after==programs[p+"Check"] and
                before["source"]==after["source"] and before["image"]!=after["image"],
                "wrong prior program, control or source")


def describe(root):
    baseline = sources(root/"Prior")
    target = sources(root/"Slop")
    require(digest(canonical(baseline))==BASE and digest(canonical(target))==TARGET and
            target==baseline|{f:target[f] for f in CHANGES},"changed compiler sources")
    compilers,programs = {},{}
    with tempfile.TemporaryDirectory(dir=root) as tmp:
        for name in TOOLS:
            image = root/name/"slop-cross"
            out = Path(tmp)/"image"
            subprocess.run(["objcopy","--strip-debug",image,out],check=True,timeout=30)
            compilers[name] = dict(image=digest(image.read_bytes()),normalized=digest(out.read_bytes()),
                                   bytes=image.stat().st_size,sources=digest(canonical(sources(root/name))))
    for mode,name in product(images.MODES,NAMES):
        dest = root/mode/name
        raw = (dest/"program").read_bytes()
        src = images.SOURCES[name if name in PEERS else "Kern"].name
        programs[mode+"/"+name] = dict(source=digest((dest/src).read_bytes()),bytes=len(raw),image=digest(raw))
    check_programs(programs)
    return dict(programs=programs,compilers=compilers,tools=images.tool_info(root/"Slop/slop-cross"),
                modules={f:digest((ROOT/f).read_bytes()) for f in MODULES},
                blocks=BLOCKS,cases={k:[digest(v.packet),digest(a)] for (_,k),(v,a) in cases().items()})


@contextmanager
def configured():
    # Build the two pinned compilers with the scalar study's file selector.
    # Reuse the exact schedules, checker and counter code from the writer.
    with patch.multiple(map_scalar,BASE=BASE,TARGET=TARGET,COMPILERS={"Prior":(),"Slop":CHANGES}), \
         patch.multiple(writer,BASE=BASE,TARGET=TARGET,GROUPS=GROUPS,BLOCKS=BLOCKS,
                        BUILDS=BUILDS,NAMES=NAMES,cases=cases,describe=describe,
                        check_programs=check_programs):
        yield


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("action",choices=("build","collect","export","verify","replay"))
    cli.add_argument("--work",type=Path)
    cli.add_argument("--archive",type=Path,default=ARCHIVE)
    cli.add_argument("--prior",type=Path)
    cli.add_argument("--cpu",type=int)
    args = cli.parse_args()
    if args.action!="replay" and args.work is None:
        cli.error("supply --work")
    if args.action in ("collect","export") and args.cpu is None:
        cli.error("supply --cpu")
    root = args.work.resolve() if args.work else None
    with configured():
        if args.action in ("build","collect"):
            if args.prior is None:
                cli.error("supply --prior")
            map_scalar.build(root,args.prior.resolve(),images.PROJECT)
            describe(root)
            if args.action=="collect":
                writer.collect(root,args.cpu)
        elif args.action=="export":
            writer_results.export(root,args.archive,args.cpu)
        else:
            meta = json.loads((args.archive/"programs.json").read_bytes())["inputs"]
            for name in MODULES:
                require(meta["modules"][name]==digest((ROOT/name).read_bytes()),"changed collector")
            writer_results.replay(args.archive,root if args.action=="verify" else None)


if __name__=="__main__":
    main()
