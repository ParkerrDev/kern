"""Measure recovery from mixed groups against the original and tuned peers."""
import argparse
import json
import platform

from build import SRC,run
from counter_memory import identity
from point_build import inspect
from scan_build import compilers
import transition_retry as retry
from transition_retry import HERE,old,p,v
from transition_probes import prev,r,w

EXTRA = ("C reset","C tagged")
PEERS = (*prev.PEERS,*EXTRA)
COPIES = {"Slop B":"Slop","Prior B":"Prior","C++":"C","C tagged B":"C tagged"}
NAMES = ("Slop","Prior",*PEERS,"Slop B","Prior B","C tagged B")
KEYS = (*prev.KEYS,"short","irregular")
PROGRAMS = ("Prior",*p.PROBES,*v.VARIANTS,*retry.RETRIES,"Slop",*PEERS)
WEBKIT = (*prev.WEBKIT,*EXTRA)


def driver():
    # Vary both the length and alignment of the runs, held out of the probes.
    text = retry.driver()
    loop = "    for (let i=0;i<rows;i++) {"
    mark = "const x = key==='above'"
    if text.count(loop)!=1 or text.count(mark)!=1:
        raise ValueError("Changed rolling fixtures")
    text = text.replace(loop,"    let next=0, high=false\n"+loop)
    return text.replace(mark,"""if (key==='irregular' && i===next) {
        high = !high
        next = i+1+(seed>>>27)
      }
      const x = high || key==='above'""")


def sources():
    paths = (SRC/"transition.c.in",SRC/"transition_runs.py")
    return {**retry.sources(),**{str(f):identity(f.read_bytes()) for f in paths},
            "irregular.js":identity(driver().encode())}


def source(word):
    text = prev.source(word)
    start = text.index("            unsigned stop = i + 4;")
    loop = text.index("            do {",start)
    head = text[:start].replace("            misses = 0;","            if (!TRACK) misses = 0;")
    head = head.replace("            items[i] = items[i+1]","            if (!TRACK) misses = 0;\n"
                        "            items[i] = items[i+1]")
    if head.count("if (!TRACK)")!=2:
        raise ValueError("Expected both homogeneous paths")
    return head+(SRC/"transition.c.in").read_text()+text[loop:]


def build(word):
    folder = HERE/word
    p.build(word)
    v.build(word)
    retry.build(word)
    old.library("./slop",word,folder/"Slop.wasm")
    path = folder/"transition.c"
    path.write_text(source(word))
    for track,name in enumerate(EXTRA):
        for mode,ext in (("-S","s"),("-c","o")):
            run("clang","--target=wasm32","-mbulk-memory","-ffreestanding","-O3",f"-DTRACK={track}",
                mode,path,"-o",folder/(name+"."+ext))
        old.events.link(folder,name,(*old.events.METHODS,"batch"))
    rust = json.loads((prev.HERE/word/"builds.json").read_bytes())["rust"]
    modules,code = {},{}
    for name in PROGRAMS:
        export = w.symbols(name,rust)["batch"]
        modules[name] = inspect(folder/(name+".wasm"),dict(batch=export),code,int(name not in PEERS))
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
    r.harness = driver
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
