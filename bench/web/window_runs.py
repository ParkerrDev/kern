"""Build the conditional window loop, peer strategies and timing controls."""
import argparse
import json
import platform

from build import SRC,run
from counter_memory import identity
from point_build import inspect
from scan_build import compilers
import pair_runs as r
import rolling_runs as old
import window_probes as probes
import window_variants as variants

HERE = probes.HERE
PEERS = (*old.PEERS,"C select","C groups")
COPIES = {"Slop B":"Slop","Prior B":"Prior","C++":"C","C groups B":"C groups"}
NAMES = ("Slop","Prior",*PEERS,"Slop B","Prior B","C groups B")
KEYS = ("valid",*variants.KEYS)


def sources():
    return {**variants.sources(),**{str(f):identity(f.read_bytes()) for f in
            (SRC/"window.c.in",SRC/"window_runs.py",SRC/"window_webkit.py")}}


def symbols(name,rust):
    return old.symbols("C" if name.startswith("C ") else name,rust)


def build(word):
    folder = HERE/word
    probes.build(word)
    variants.build(word)
    old.library("./slop",word,folder/"Slop.wasm")
    original = old.HERE/word
    for name in old.PEERS:
        (folder/(name+".wasm")).write_bytes((original/(name+".wasm")).read_bytes())
    text = (SRC/"events.c").read_text()
    if word=="i32":
        text = text.replace("long long word","int word")
    source = folder/"window.c"
    source.write_text(text+"\n"+(SRC/"window.c.in").read_text())
    for group,name in enumerate(("C select","C groups")):
        for mode,ext in (("-S","s"),("-c","o")):
            run("clang","--target=wasm32","-mbulk-memory","-ffreestanding","-O3",f"-DGROUP={group}",
                mode,source,"-o",folder/(name+"."+ext))
        old.events.link(folder,name,(*old.events.METHODS,"batch"))
    rust = json.loads((original/"builds.json").read_bytes())["rust"]
    modules,code = {},{}
    for name in ("Prior",*probes.PROBES,*variants.VARIANTS,"Slop",*PEERS):
        path = folder/(name+".wasm")
        export = symbols(name,rust)["batch"]
        modules[name] = inspect(path,dict(batch=export),code,int(name not in PEERS))
    meta = dict(previous=probes.BASE,sources=sources(),versions=compilers(),machine=platform.machine(),
                modules=modules,rust=rust,generated=identity(source.read_bytes()))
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
        files[name] = dict(wasm=data,base=131072 if key in PEERS else 0,exports=symbols(key,meta["rust"]))
    dest = folder/tag
    dest.mkdir()
    r.harness = variants.driver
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
