"""Time consecutive updates against prior Slop, Rust, Zig and seven C loops."""
import argparse
from functools import partial

import window_ahead as ahead
import window_compact as compact
import window_quads as quads
from window_triple import (SRC,BASE,HERE,HISTORY,old,prev,w,r,replace,identity,read,run)

ROLLING = SRC/"history/rolling/builds.json"
RUST = read(ROLLING)["i32"]["rust"]
PEERS = (*prev.PEERS,"C triples","Rust")
PANELS = {"simple":("Slop","C","Zig","Slop B"),
          "languages":("Slop","Prior","Rust","Slop B"),
          "groups":("Slop","C recent","C lanes","Slop B"),
          "singles":("Slop","C resume","C sparse","Slop B"),
          "updates":("Slop","C pairs","C triples","Slop B")}
KEYS = (*prev.KEYS,"steady","broken","quartets")
LAYOUTS = prev.LAYOUTS
ENGINES = prev.ENGINES
SELECTED = {"i32":"Run","i64":"Dwords"}


def driver(count):
    return replace(prev.driver(count),"const x = key==='mist'", """if ((key==='broken' || key==='quartets') && i===next) {
        until = i+4
        next = i+5+((seed>>>16)&255)
      }
      const x = key==='steady' ? (i%43 ? single : seed&65535) :
                key==='broken' ? (i<until && i!==until-2 ? seed&65535 : single) :
                key==='quartets' ? (i<until ? seed&65535 : single) :
                key==='mist'""")


def sources(count):
    paths = (SRC/"window_triples.c.in",SRC/"window_triples_runs.py",ROLLING)
    return {**quads.sources(),**ahead.sources(),**compact.sources(),
            **{str(f):identity(f.read_bytes()) for f in paths},
            "triples.js":identity(driver(count).encode())}


def source(word):
    return replace(prev.source(word),(SRC/"window_pairs.c.in").read_text(),(SRC/"window_triples.c.in").read_text())


def build(word):
    folder = HERE/word
    previous = read(HISTORY/"builds.json")[word]["modules"]
    for name in prev.PEERS:
        data = (prev.HERE/word/(name+".wasm")).read_bytes()
        if identity(data)["sha256"]!=previous[name]["sha256"]:
            raise ValueError("Different historical peer")
        (folder/(name+".wasm")).write_bytes(data)
    rust = read(ROLLING)[word]
    if rust["rust"]!=RUST or identity((folder/"Rust.wasm").read_bytes())["sha256"]!=rust["modules"]["Rust"]["sha256"]:
        raise ValueError("Changed Rust loop")
    path = folder/"triples.c"
    path.write_text(source(word))
    for mode,ext in (("-S","s"),("-c","o")):
        run("clang","--target=wasm32","-mbulk-memory","-msimd128","-ffreestanding",
            "-O3",mode,path,"-o",folder/("C triples."+ext))
    old.events.link(folder,"C triples",(*old.events.METHODS,"batch"))
    fields = [flag for key in old.events.METHODS for flag in ("--export",key+(":i32" if word=="i32" else ""))]
    path = folder/"Slop.wasm"
    run("./slop","build",old.events.KERN,"--target","wasm32","--io","--batch","--opt","--simd",*fields,"-o",path)
    if run("wasm2wat",path)!=run("wasm2wat",folder/(SELECTED[word]+".wasm")):
        raise ValueError("Unexpected change from the selected probe")


def study(word,cpu,panel,tag):
    dest = HERE/word/(panel+"-"+tag)
    dest.mkdir()
    files = {}
    for name in PANELS[panel]:
        key = name.removesuffix(" B")
        data = (HERE/word/(key+".wasm")).read_bytes()
        files[name] = dict(wasm=data,base=131072 if key in PEERS else 0,exports=w.symbols(key,RUST))
    count = LAYOUTS[tag]
    r.harness = partial(driver,count)
    r.ROWS,r.PASSES,r.ENGINES = old.ROWS,1,ENGINES
    r.study(dest,cpu,dict.fromkeys(KEYS,old.WIDTHS[word]),files,sources(count))


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--cpu",type=int)
    cli.add_argument("--trial",choices=tuple(LAYOUTS))
    args = cli.parse_args()
    if args.cpu is None:
        for word in old.WIDTHS:
            build(word)
    else:
        for i,tag in enumerate(LAYOUTS):
            if not args.trial or args.trial==tag:
                for word in list(old.WIDTHS)[::-1 if i else 1]:
                    for panel in list(PANELS)[::-1 if i else 1]:
                        print(word,panel,tag,flush=True)
                        study(word,args.cpu,panel,tag)
