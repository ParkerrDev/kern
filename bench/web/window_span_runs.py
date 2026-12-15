"""Compare recovery after sparse errors and changes in reading quality."""
import argparse
import json
import platform

from build import SRC,run
from counter_memory import identity
from point_build import inspect
from scan_build import compilers
import window_span_tags as tags
from window_span_tags import bands,packed,p,old,HERE,prev
from window_span_packed import recovery,retry
from window_span_retry import v
from window_span_probes import r,w

PEERS = (*prev.PEERS,"C recent")
COPIES = {**prev.COPIES,"C recent B":"C recent"}
NAMES = ("Slop","Prior",*PEERS,"Slop B","Prior B","C tagged B","C recent B")
KEYS = (*prev.KEYS,"islands","switch","bands","drift")
PROGRAMS = ("Prior",*p.PROBES,*v.VARIANTS,*retry.RETRIES,*recovery.CANDIDATES,
            *packed.PLANS,*bands.PLANS,*tags.FORMS,"Slop",*PEERS)
WEBKIT = (*prev.WEBKIT,"C recent")


def driver():
    # Alternate between noise and clean readings for 257 to 4352 rows.
    # No exploratory schedule uses Drift.
    return p.replace(bands.driver(),"const x = (key==='bands'", """if (key==='drift' && i===next) {
        high = !high
        next = i+257+(seed>>>20)
      }
      const noisy = key==='drift' && high && (seed>>>30)===0
      const x = noisy || (key==='bands'""").replace("change || high ||","change || (key==='irregular' && high) ||")


def sources():
    paths = (SRC/"window_span.c.in",SRC/"window_span_runs.py")
    return {**tags.sources(),**{str(f):identity(f.read_bytes()) for f in paths},
            "drift.js":identity(driver().encode())}


def source(word):
    text = prev.prev.source(word)
    start = text.index("            unsigned stop = i + 4;")
    loop = text.index("            do {",start)
    head = p.replace(text[:start],"            misses = 0;\n","")
    head = p.replace(head,"unsigned i = 0, misses = 0,","unsigned i = 0, misses = 0, deadline = 0,")
    return head+(SRC/"window_span.c.in").read_text()+text[loop:]


def build(word):
    folder = HERE/word
    for group in (p,v,retry,recovery,packed,bands,tags):
        group.build(word)
    old.library("./slop",word,folder/"Slop.wasm")
    path = folder/"recent.c"
    path.write_text(source(word))
    for mode,ext in (("-S","s"),("-c","o")):
        run("clang","--target=wasm32","-mbulk-memory","-ffreestanding","-O3",
            mode,path,"-o",folder/("C recent."+ext))
    old.events.link(folder,"C recent",(*old.events.METHODS,"batch"))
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
