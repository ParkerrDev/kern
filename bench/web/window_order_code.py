"""Rebuild the controls, save V8 listings and capture WebKit outside timed trials."""
import argparse
import json
import os
import platform
import subprocess
import sys

from bench import measure
from point_build import inspect
from scan_build import compilers
import window_listing as jsc
import window_reuse as reuse
import window_vectors as vectors
import window_late as late
import window_order_runs as b
from window_order_runs import HERE,deep,o,old,r,run,span,w

PROBES = dict(reuse=reuse,vectors=vectors,lanes=deep.lanes,late=late,prefix=deep.prefix,deep=deep)
WEBKIT = ("Slop",*b.PEERS,"Vector")
PROGRAMS = (*WEBKIT,*(n for study in PROBES.values() for n in study.NAMES[1:]))


def controls(word,compiler):
    # Only these historical controls are needed. Require their archived digests.
    folder = span.HERE/word
    folder.mkdir(parents=True,exist_ok=True)
    old.library(compiler,word,folder/"Slop.wasm")
    old.events.NUMBERS.mkdir(exist_ok=True,parents=True)
    old.events.number_sources()
    old.carry.native_loops(word,folder)
    for name in ("C","Zig"):
        (folder/(name+".wasm")).write_bytes((folder/(name+" loop.wasm")).read_bytes())
    path = folder/"recent.c"
    path.write_text(span.source(word))
    for mode,ext in (("-S","s"),("-c","o")):
        run("clang","--target=wasm32","-mbulk-memory","-ffreestanding","-O3",
            mode,path,"-o",folder/("C recent."+ext))
    old.events.link(folder,"C recent",(*old.events.METHODS,"batch"))
    o.modules(word)


def listings(word,study=b,programs=PROGRAMS,baseline=o.BASE):
    folder = study.HERE/word
    modules,code = {},{}
    rust = getattr(study,"RUST",{})
    for name in programs:
        public = int(name not in study.PEERS and name!="Swap")
        fn = dict(batch=w.symbols(name,rust)["batch"])
        modules[name] = inspect(folder/(name+".wasm"),fn,code,public)
    meta = dict(previous=baseline,sources=study.sources(0),versions=compilers(),machine=platform.machine(),
                modules=modules,rust=rust,generated=study.identity(study.source(word).encode()))
    for name,data in (("builds",meta),("code",code)):
        (folder/(name+".json")).write_text(json.dumps(data,indent=2)+"\n")


def dump(word,tag,name,study=b):
    folder = study.HERE/word
    path = folder/(name+".wasm")
    file = dict(wasm=r.encoded(path.read_bytes()),base=131072 if name in study.PEERS else 0,
                exports=w.symbols(name,getattr(study,"RUST",{})))
    payload = dict(files={name:file},arity=dict(scattered=old.WIDTHS[word]),
                   rows=old.ROWS,passes=1,reverse=False,orders=[[name]]*6)
    env = dict(os.environ,DEBUG="pw:browser",JSC_dumpOMGDisassembly="true",JSC_useConcurrentJIT="false")
    script = folder/(tag+".js")
    script.write_text(study.driver(study.LAYOUTS[tag]))
    out = folder/(name+"."+tag+".asm")
    with out.open("w") as f:
        subprocess.run([sys.executable,__file__,"--single",str(script.resolve()),tag],env=env,
                       input=json.dumps(payload),text=True,stdout=f,stderr=f,check=True,timeout=90)
    meta = o.read(folder/"builds.json")["modules"][name]
    print(word,tag,name,jsc.listing(out,meta)["digest"],flush=True)


def webkit(builds,study=b,programs=WEBKIT):
    return {word:{tag:{name:jsc.listing(study.HERE/word/(name+"."+tag+".asm"),meta["modules"][name])
                       for name in programs} for tag in study.LAYOUTS} for word,meta in builds.items()}


if __name__=="__main__":
    if sys.argv[1:2]==["--single"]:
        data = measure("webkit",json.load(sys.stdin),sys.argv[2])
        if data["pages"]!=[1]*b.LAYOUTS[sys.argv[3]]:
            raise ValueError("Missing reservations")
    else:
        cli = argparse.ArgumentParser(description=__doc__)
        cli.add_argument("--baseline",help="path to the compiler built at "+o.BASE)
        cli.add_argument("--webkit",action="store_true")
        args = cli.parse_args()
        for word in old.WIDTHS:
            if args.baseline:
                controls(word,args.baseline)
                for study in PROBES.values():
                    study.build(word)
                b.build(word)
            listings(word)
            if args.webkit:
                for tag in b.LAYOUTS:
                    for name in WEBKIT:
                        dump(word,tag,name)
