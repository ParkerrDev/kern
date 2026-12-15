"""Measure read-only loop changes after restoring the original insertion code."""
import argparse
from itertools import product
from pathlib import Path
import shutil
import subprocess

from . import digest, images, map_paths, map_spans as study, scalar_slots, single_search
from ..contract import require

TARGET = "8eadebb010aba0a2c844414b53aa0545fde1b82432d8b55a1166c541945e1a5c"
FOLLOW = {
    "reader":(("Reader","Bulk","Batch","Combined","Check"),(10070711,12118219)),
    "reader-peers":(("Reader","Clang","GCC","Rust"),(18934889,67128881)),
    "original-peers":(("Scalar","OriginalCopy","Clang","GCC","Rust"),(71241919,96711883)),
}
GROUPS = study.GROUPS | FOLLOW


def binary(work,mode,name):
    if name in ("Reader","Check","OriginalCopy"):
        return work/mode/name/"program"
    return study.binary(work,mode,name)


def prepare(work,prior):
    target = work/"Reader"
    target.mkdir()
    for f in map_paths.sources(prior):
        (target/f).parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(prior/f,target/f)
    runtime = images.PROJECT/map_paths.RUNTIME
    require(digest(runtime.read_bytes())==TARGET,"expected reader study sources")
    shutil.copyfile(runtime,target/map_paths.RUNTIME)
    subprocess.run(["make","-j1","slop-cross"],cwd=target,check=True,timeout=90)
    for mode,n in product(images.MODES,("Reader","OriginalCopy")):
        ref = "Bulk" if n=="Reader" else "Scalar"
        src = binary(work,mode,ref).with_name("kernels.kn")
        out = binary(work,mode,n)
        out.parent.mkdir(parents=True)
        code = out.with_name("kernels.kn")
        shutil.copyfile(src,code)
        subprocess.run([target/"slop-cross","build",code,*images.KERN,"-o",out],check=True,timeout=30)
        subprocess.run([target/"slop-cross","audit",out],capture_output=True,check=True,timeout=30)
        if n=="Reader":
            shutil.copytree(out.parent,work/mode/"Check")


def describe(work,initial):
    programs = dict(initial["programs"])
    for mode,n in product(images.MODES,("Reader","Check","OriginalCopy")):
        key = mode+"/"+n
        path = binary(work,mode,n)
        ref = programs[mode+("/Scalar" if n=="OriginalCopy" else "/Bulk")]
        require(digest(path.with_name("kernels.kn").read_bytes())==ref["source"],"different task")
        raw = path.read_bytes()
        programs[key] = dict(ref,bytes=len(raw),image=digest(raw))
        if n=="OriginalCopy":
            require(programs[key]==ref,"different scalar image")
        if n=="Check":
            require(programs[key]==programs[mode+"/Reader"],"changed timing control")
    version = [digest((work/"Reader"/f).read_bytes()) for f in (map_paths.RUNTIME,"slop-cross")]
    require(version[0]==TARGET,"different reader")
    return dict(initial,programs=programs,follow=digest(Path(__file__).read_bytes()),
                versions=initial["versions"] | {"Reader":version})


def spec(meta,names):
    sources = {m+"/Kern":meta["programs"][m+"/"+names[0]] for m in images.MODES}
    return dict(meta,programs=meta["programs"] | sources)


def run(work,cpu):
    meta = describe(work,study.describe(work))
    for group,(names,seeds) in FOLLOW.items():
        folder = work/group
        if cpu is not None:
            for mode,name in product(images.MODES,names):
                dest = folder/mode/("Kern" if name==names[0] else name)
                dest.mkdir(parents=True)
                shutil.copy(binary(work,mode,name),dest/"program")
        with study.schedule(names):
            print(group,flush=True)
            inputs = spec(meta,names)
            if cpu is not None:
                scalar_slots.collect(folder,study.cases(),seeds,inputs,cpu,False)
            single_search.run(folder,study.cases(),seeds,inputs,None)
        require(describe(work,study.describe(work))==meta,"changed follow-up inputs")


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("work",type=Path)
    cli.add_argument("--prior",type=Path)
    cli.add_argument("--collect",type=int,metavar="CPU")
    args = cli.parse_args()
    root = args.work.resolve()
    if args.collect is not None:
        require(args.prior,"specify the baseline")
        prepare(root,args.prior.resolve())
    run(root,args.collect)
