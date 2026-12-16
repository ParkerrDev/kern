"""Check the scalar key register change against the full map resolution study."""
import argparse
from itertools import product
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
from unittest.mock import patch

from . import ROOT, bulk, canonical, digest, images, map_resolve, map_writer as writer, writer_results
from .map_writer import BUILDS, CALLERS, NAMES, PEERS, TOOLS, sources, tool
from ..contract import require

ARCHIVE = ROOT/"history/map_register"
BASE = "17c8eb7f8215da8215ccecd38430955854116d59ebbf3419ad6846722f2390a6"
TARGET = "ad87ec1c89318004cdc8dd27ed0170ae01d1d62d2647386757c17f919e43aaf8"
CHANGES = ("native/task/runtime.s","src/task_native.s")
GROUPS = {
    "scalar":(("Slop","Prior","Check","Clang"),(107102889,108287393)),
    "scalar-peers":(("Slop","Check","GCC","Rust"),(109114053,110560819)),
}
BLOCKS = 48
cases = map_resolve.cases


def check_programs(programs):
    old = json.loads((map_resolve.ARCHIVE/"programs.json").read_bytes())["inputs"]["programs"]
    require(programs.keys()==old.keys(),"wrong program inventory")
    for mode in images.MODES:
        p = mode+"/"
        for peer in PEERS:
            require(programs[p+peer]==old[p+peer],"changed peer")
        for name,(prior,copy) in CALLERS.items():
            new,before = programs[p+name],programs[p+prior]
            require(before==old[p+name] and new==programs[p+copy] and
                    new["source"]==before["source"] and (new["image"]!=before["image"])==(name=="Slop"),
                    "wrong baseline, source or duplicate")


def build(root,prior,candidate):
    base = sources(prior)
    require(digest(canonical(base))==BASE,"use the published prior sources")
    root.mkdir(parents=True)
    for name in TOOLS:
        work = root/name
        for f in base:
            (work/f).parent.mkdir(exist_ok=True,parents=True)
            source = candidate if name=="Slop" and f in CHANGES else prior
            shutil.copyfile(source/f,work/f)
        require(digest(canonical(sources(work)))==(TARGET if name=="Slop" else BASE),"unexpected compiler source")
        subprocess.run(["make","-j1","slop-cross"],cwd=work,check=True,timeout=90)
    source = root/"batch.kn"
    source.write_text(bulk.source())
    for mode in images.MODES:
        for peer in PEERS:
            images.build(root,mode,peer)
        for name in BUILDS:
            dest = root/mode/name
            dest.mkdir()
            src = dest/"kernels.kn"
            task = source if name in ("Batch","Twin","Earlier") else images.SOURCES["Kern"]
            src.write_text(images.source_text(task,mode))
            compiler = root/tool(name)/"slop-cross"
            out = dest/"program"
            subprocess.run([compiler,"build",src,*images.KERN,"-o",out],check=True,timeout=30)
            subprocess.run([compiler,"audit",out],capture_output=True,check=True,timeout=30)


def describe(root):
    baseline = sources(root/"Prior")
    target = sources(root/"Slop")
    require(digest(canonical(baseline))==BASE and digest(canonical(target))==TARGET and
            {f for f in baseline if target[f]!=baseline[f]}==set(CHANGES),"changed compiler sources")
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
                modules={f:digest((ROOT/f).read_bytes()) for f in
                         ("map_register.py","map_resolve.py","map_probe.py","map_column.py",
                          "map_writer.py","map_stride.py","map_paths.py","bulk.py","scalar_slots.py",
                          "two_fields.py","measure.py","images.py","bounded_replay.py")},
                blocks=BLOCKS,cases={k:[digest(v.packet),digest(a)] for (_,k),(v,a) in cases().items()})


def configured():
    return patch.multiple(writer,BASE=BASE,TARGET=TARGET,BLOCKS=BLOCKS,GROUPS=GROUPS,
                          cases=cases,describe=describe,check_programs=check_programs)


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("action",choices=("build","collect","export","verify","replay"))
    cli.add_argument("--work",type=Path)
    cli.add_argument("--archive",type=Path,default=ARCHIVE)
    cli.add_argument("--prior",type=Path)
    cli.add_argument("--cpu",type=int)
    args = cli.parse_args()
    if args.action!="replay" and not args.work:
        cli.error("supply --work")
    if args.action in ("collect","export") and args.cpu is None:
        cli.error("supply --cpu")
    root = args.work.resolve() if args.work else None
    with configured():
        if args.action in ("build","collect"):
            if not args.prior:
                cli.error("supply --prior")
            build(root,args.prior.resolve(),images.PROJECT)
            describe(root)
            if args.action=="collect":
                writer.collect(root,args.cpu)
        elif args.action=="export":
            writer_results.export(root,args.archive,args.cpu)
        else:
            meta = json.loads((args.archive/"programs.json").read_bytes())["inputs"]
            for name,pin in meta["modules"].items():
                require(name in {p.name for p in ROOT.glob("*.py")} and
                        digest((ROOT/name).read_bytes())==pin,"changed collector")
            writer_results.replay(args.archive,root if args.action=="verify" else None)
