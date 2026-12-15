"""Compare two independent x86 map runtime experiments with the same program."""
import argparse
from contextlib import contextmanager
from functools import cache
from itertools import product
import json
from pathlib import Path
import shutil
import subprocess

from . import ROOT, bulk, canonical, digest, generate, images, measure, oracle, scalar_slots
from . import single_search, two_fields
from ..contract import require

ARCHIVE = ROOT/"history/map_paths"
COMPILER = "90d9e1f96b9889c03f0483d87136b1d921053afa97716ffd04ce5aaa43d6cb1b"
PATCHES = {"Bulk":(), "Rows":("rows",), "Pairs":("pairs",), "Kern":("rows","pairs")}
GROUPS = {"changes":(("Kern","Bulk","Rows","Pairs","Same"),(3761443,5710913)),
          "peers":(("Kern","Scalar","GCC","Clang","Rust"),(8676457,3127199))}
RUNTIME = "native/task/runtime.s"


@cache
def cases():
    data = {}
    for size in (4096,65536):
        v = generate.primary("hash_map_lookup",761937,size)
        data[str(size)] = (v,oracle.answer(v.operation,v.packet))
    data.update(bulk.requests())
    return {(m,k):pair for m in images.MODES for k,pair in data.items()}


def sources(folder):
    files = {str(f.relative_to(folder)):digest(f.read_bytes()) for d in ("src","native")
             for f in (folder/d).rglob("*") if f.suffix in (".s",".inc")}
    files["Makefile"] = digest((folder/"Makefile").read_bytes())
    require(digest(canonical(files))==COMPILER,"expected compiler sources from 6281c31")
    return files


def build(root,prior):
    root.mkdir(parents=True)
    code = root/"bulk.kn"
    code.write_text(bulk.source())
    files = sources(prior)
    for name,patches in PATCHES.items():
        path = root/name
        for k in files:
            (path/k).parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(prior/k,path/k)
        for patch in patches:
            subprocess.run(["patch","-s","-F0","-p1"],cwd=path,check=True,timeout=10,
                           input=(ARCHIVE/(patch+".patch")).read_bytes())
        subprocess.run(["make","-j1","slop-cross"],cwd=path,check=True,timeout=90)
        compiler = path/"slop-cross"
        for mode in images.MODES:
            folder = root/mode/name
            folder.mkdir(parents=True)
            src = folder/"kernels.kn"
            src.write_text(images.source_text(code,mode))
            out = folder/"program"
            subprocess.run([compiler,"build",src,*images.KERN,"-o",out],check=True,timeout=30)
            subprocess.run([compiler,"audit",out],capture_output=True,check=True,timeout=30)
    for mode in images.MODES:
        shutil.copytree(root/mode/"Kern",root/mode/"Same")
        for n in GROUPS["peers"][0][2:]:
            images.build(root,mode,n)
        folder = root/"original"
        images.build(folder,mode,"Kern",compiler=root/"Bulk/slop-cross")
        (folder/mode/"Kern").rename(root/mode/"Scalar")


def describe(root):
    pinned = json.loads((scalar_slots.PUBLISHED/"programs.json").read_bytes())
    previous = pinned["reports"]["operations"]["inputs"]["programs"]
    require((root/"bulk.kn").read_text()==bulk.source(),"changed task")
    programs = {}
    names = sorted(set(n for group,_ in GROUPS.values() for n in group))
    for mode,n in product(images.MODES,names):
        ref = "Kern" if n=="Scalar" else n
        src = root/"bulk.kn" if n in PATCHES or n=="Same" else images.SOURCES[ref]
        folder = root/mode/n
        built = folder/("kernels.kn" if src.name=="bulk.kn" else src.name)
        require(built.read_text()==images.source_text(src,mode),"changed program source")
        raw = (folder/"program").read_bytes()
        programs[mode+"/"+n] = dict(image=digest(raw),source=digest(built.read_bytes()),bytes=len(raw))
        if n in GROUPS["peers"][0][1:]:
            require(programs[mode+"/"+n]==previous[mode+"/"+ref],"different scalar study program")
    for mode in images.MODES:
        require(programs[mode+"/Kern"]==programs[mode+"/Same"],"changed control")
    return dict(programs=programs,tools=images.tool_info(root/"Bulk/slop-cross"),compiler=COMPILER,
                versions={n:[digest((root/n/k).read_bytes()) for k in (RUNTIME,"slop-cross")] for n in PATCHES},
                changes={p:digest((ARCHIVE/(p+".patch")).read_bytes()) for p in ("rows","pairs")},
                study=digest(Path(__file__).read_bytes()),
                modules={m.__name__:digest(Path(m.__file__).read_bytes())
                         for m in (scalar_slots,bulk,two_fields,measure,images,generate,oracle,single_search)},
                cases={k:[digest(v.packet),digest(a)] for (_,k),(v,a) in cases().items()})


@contextmanager
def group_names(names):
    original = two_fields.NAMES
    try:
        two_fields.NAMES = names
        yield
    finally:
        two_fields.NAMES = original


def run(work,meta,cpu):
    for key,(names,seeds) in GROUPS.items():
        group = work/key
        if cpu is not None:
            group.mkdir()
            for mode,n in product(images.MODES,names):
                shutil.copytree(work/mode/n,group/mode/n,ignore=shutil.ignore_patterns("target"))
        with group_names(names):
            if cpu is not None:
                scalar_slots.collect(group,cases(),seeds,meta,cpu,False)
            single_search.run(group,cases(),seeds,meta,None)
        require(describe(work)==meta,"changed study inputs")


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("work",type=Path)
    cli.add_argument("--prior",type=Path)
    cli.add_argument("--collect",type=int,metavar="CPU")
    args = cli.parse_args()
    root = args.work.resolve()
    if args.collect is not None:
        require(args.prior,"specify the baseline source folder")
        build(root,args.prior.resolve())
    run(root,describe(root),args.collect)
