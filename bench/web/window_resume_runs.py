"""Measure recovery after sparse valid rows, including two held-out patterns."""
import argparse
from functools import partial

from build import SRC,run
from counter_memory import identity
from pair_report import read
import window_blocks as blocks
from window_resume import prev,r,w,old,HERE,HISTORY,replace
from window_follow import driver as probes

PEERS = (*prev.PEERS,"C resume")
PANELS = {"compiler":("Slop","Prior","C resume","Slop B"),
          "peers":("Slop",*prev.PEERS,"Slop B")}
KEYS = (*prev.KEYS,"couple","dense","steps","patches","salt")
LAYOUTS = prev.LAYOUTS
ENGINES = prev.o.ENGINES


def driver(count):
    text = replace(probes(count),"let next=0, high=false","let next=0, high=false, until=0")
    return replace(text,"const x = key==='couple'", """if (key==='patches' && i===next) {
        until = i+1+(seed>>>28)
        next = i+257+(seed>>>18 & 1023)
      }
      const x = key==='patches' ? (i<until ? seed&65535 : single) :
                key==='salt' ? ((seed>>>26)===0 ? seed&65535 : single) :
                key==='couple'""")


def sources(count):
    paths = (SRC/"window_resume.c.in",SRC/"window_resume_runs.py")
    return {**blocks.sources(),**{str(f):identity(f.read_bytes()) for f in paths},
            "resume.js":identity(driver(count).encode())}


def source(word):
    marker = "                misses = 0;\n"
    loop = replace(prev.span.source(word),marker,marker+(SRC/"window_resume.c.in").read_text())
    return "#include <wasm_simd128.h>\n"+loop


def build(word):
    folder = HERE/word
    modules = read(HISTORY/"builds.json")[word]["modules"]
    for name in prev.PEERS:
        data = (prev.HERE/word/(name+".wasm")).read_bytes()
        if identity(data)["sha256"]!=modules[name]["sha256"]:
            raise ValueError("Different historical peer")
        (folder/(name+".wasm")).write_bytes(data)
    path = folder/"resume.c"
    path.write_text(source(word))
    for mode,ext in (("-S","s"),("-c","o")):
        run("clang","--target=wasm32","-mbulk-memory","-msimd128","-ffreestanding",
            "-O3",mode,path,"-o",folder/("C resume."+ext))
    old.events.link(folder,"C resume",(*old.events.METHODS,"batch"))
    fields = [flag for key in old.events.METHODS for flag in ("--export",key+(":i32" if word=="i32" else ""))]
    path = folder/"Slop.wasm"
    run("./slop","build",old.events.KERN,"--target","wasm32","--io","--batch","--opt","--simd",*fields,"-o",path)
    if run("wasm2wat",path)!=run("wasm2wat",folder/"Half.wasm"):
        raise ValueError("Unexpected change from the selected probe")


def study(word,cpu,panel,tag):
    dest = HERE/word/(panel+"-"+tag)
    dest.mkdir()
    files = {}
    for name in PANELS[panel]:
        key = name.removesuffix(" B")
        data = (HERE/word/(key+".wasm")).read_bytes()
        files[name] = dict(wasm=data,base=131072 if key in PEERS else 0,exports=w.symbols(key,{}))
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
