"""Compile a rolling sum with byte offsets and time seven input patterns."""
import argparse
import json
import platform

from build import SRC,run
from counter_memory import identity
from point_build import inspect
from scan_build import compilers
import cursor_retry as retry
from cursor_retry import HERE,old,r,w,v
from cursor_variants import p

PEERS = (*w.PEERS,"C bytes")
COPIES = {"Slop B":"Slop","Prior B":"Prior","C++":"C","C select B":"C select"}
NAMES = ("Slop","Prior","Grouped",*PEERS,"Slop B","Prior B","C select B")
KEYS = (*w.KEYS,"pulse","sparse")
PROGRAMS = ("Prior","Grouped",*p.PROBES,*v.VARIANTS,*retry.RETRIES,"Slop",*PEERS)
WEBKIT = ("Prior","Slop","C","Zig","C select","C groups","C bytes")


def sources():
    files = (SRC/"cursor.c.in",SRC/"cursor_runs.py")
    return {**retry.sources(),**{str(f):identity(f.read_bytes()) for f in files}}


def source(word):
    text = (SRC/"events.c").read_text()
    if word=="i32":
        text = text.replace("long long word","int word")
    return text+"\n"+(SRC/"cursor.c.in").read_text()


def build(word):
    folder = HERE/word
    p.build(word)
    v.build(word)
    retry.build(word)
    old.library(w.HERE/w.probes.BASE[:7],word,folder/"Grouped.wasm")
    old.library("./slop",word,folder/"Slop.wasm")
    path = folder/"cursor.c"
    path.write_text(source(word))
    for mode,ext in (("-S","s"),("-c","o")):
        run("clang","--target=wasm32","-mbulk-memory","-ffreestanding","-O3",
            mode,path,"-o",folder/("C bytes."+ext))
    old.events.link(folder,"C bytes",(*old.events.METHODS,"batch"))
    rust = json.loads((w.HERE/word/"builds.json").read_bytes())["rust"]
    modules,code = {},{}
    for name in PROGRAMS:
        path = folder/(name+".wasm")
        export = w.symbols(name,rust)["batch"]
        modules[name] = inspect(path,dict(batch=export),code,int(name not in PEERS))
    meta = dict(previous=p.BASE,sources=sources(),versions=compilers(),machine=platform.machine(),
                modules=modules,rust=rust,generated=identity(source(word).encode()))
    for name,data in (("builds",meta),("code",code)):
        (folder/(name+".json")).write_text(json.dumps(data,indent=2)+"\n")


def study(word,tag,cpu):
    folder = HERE/word
    meta = json.loads((folder/"builds.json").read_bytes())
    files = {}
    for name in NAMES:
        key = name.removesuffix(" B")
        data = (folder/(key+".wasm")).read_bytes()
        if identity(data)["sha256"]!=meta["modules"][key]["sha256"] or meta["sources"]!=sources():
            raise ValueError("Rebuild after a module or source change")
        files[name] = dict(wasm=data,base=131072 if key in PEERS else 0,exports=w.symbols(key,meta["rust"]))
    dest = folder/tag
    dest.mkdir()
    r.harness = retry.driver
    r.ROWS,r.PASSES = old.ROWS,1
    r.study(dest,cpu,dict.fromkeys(KEYS,old.WIDTHS[word]),files,sources())


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--trial",choices=("first","second"))
    cli.add_argument("--cpu",type=int)
    args = cli.parse_args()
    if args.trial and args.cpu is None:
        cli.error("timings require --cpu")
    for word in (list(old.WIDTHS)[::-1] if args.trial=="second" else old.WIDTHS):
        if args.trial:
            study(word,args.trial,args.cpu)
        else:
            build(word)
