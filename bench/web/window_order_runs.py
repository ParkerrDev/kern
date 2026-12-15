"""Compare an opt-in vector prefix with scalar Slop and four checked peers."""
import argparse
from functools import partial

from build import run,SRC
from counter_memory import identity
import window_order as o
import window_deep as deep
from window_order import HERE,old,span,w,r

PEERS = (*o.PEERS,"C lanes")
PANELS = {"compiler":("Vector","Slop","Vector B","Slop B"),
          "peers":("Vector",*PEERS,"Vector B")}
KEYS = (*span.KEYS,"mixedHigh","rotate","gaps")
LAYOUTS = {"open":0,"reserved":8}


def driver(count):
    source = deep.lanes.driver(count)
    return span.p.replace(source,"const x = key==='mixedHigh'", """const single = 2**(16+(seed>>>28)%15)
      const x = key==='rotate' ? single :
                key==='gaps' ? (i%509 ? single : seed&65535) :
                key==='mixedHigh'""")


def sources(count):
    paths = (SRC/"window_lanes.c.in",SRC/"window_order_runs.py")
    return {**deep.sources(),**{str(f):identity(f.read_bytes()) for f in paths},
            "prefix.js":identity(driver(count).encode())}


def source(word):
    marker = "                misses = 0;\n"
    loop = span.p.replace(span.source(word),marker,marker+(SRC/"window_lanes.c.in").read_text())
    return "#include <wasm_simd128.h>\n"+loop


def build(word):
    folder = HERE/word
    old_files = o.modules(word)
    for key in ("Slop",*o.PEERS):
        dest = folder/(key+".wasm")
        if dest.exists() and dest.read_bytes()!=old_files[key]["wasm"]:
            raise ValueError("Different historical module")
        dest.write_bytes(old_files[key]["wasm"])
    path = folder/"lanes.c"
    path.write_text(source(word))
    for mode,ext in (("-S","s"),("-c","o")):
        run("clang","--target=wasm32","-mbulk-memory","-msimd128","-ffreestanding",
            "-O3",mode,path,"-o",folder/("C lanes."+ext))
    old.events.link(folder,"C lanes",(*old.events.METHODS,"batch"))
    fields = [flag for key in old.events.METHODS for flag in ("--export",key+(":i32" if word=="i32" else ""))]
    path = folder/"Vector.wasm"
    run("./slop","build",old.events.KERN,"--target","wasm32","--io","--batch","--opt","--simd",*fields,"-o",path)
    if run("wasm2wat",path)!=run("wasm2wat",folder/"More.wasm"):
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
    r.ROWS,r.PASSES,r.ENGINES = old.ROWS,1,o.ENGINES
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
