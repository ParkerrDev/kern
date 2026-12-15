"""Hold the program and timing order fixed while changing when memory is allocated."""
import argparse
from functools import partial

from build import OUT,SRC
from counter_memory import identity
from pair_report import read
import window_span_runs as span
from window_span_runs import old,r,w

BASE = "261e0cfadfacb6bb8228ae92f03a21422e95c271"
HERE = OUT/"window-order"
ARCHIVE = SRC/"history/window-spans"
PEERS = ("C","Zig","C recent")
NAMES = ("Slop","C","Zig","C recent","Slop B","C recent B")
KEYS = ("short","irregular","drift")
ENGINES = r.ENGINES
LAYOUTS = {"early":0,"held":8,"again":8,"last":0}


def driver(count):
    source = span.driver()
    allocate = f"""const held = Array.from({{length:{count}}}, () => new WebAssembly.Memory({{initial:1}}))
  const creation = Object.keys(files)"""
    source = span.p.replace(source,"const creation = Object.keys(files)",allocate)
    return span.p.replace(source,"return {creation,results}",
                          "return {creation,results,pages:held.map(m => m.buffer.byteLength/65536)}")


def sources(count):
    file = SRC/"window_order.py"
    return {**span.sources(),str(file):identity(file.read_bytes()),
            "allocation.js":identity(driver(count).encode())}


def trial(word,cpu,tag,files,keys,engines,count,fingerprint):
    dest = HERE/word/tag
    dest.mkdir(parents=True)
    r.harness = partial(driver,count)
    r.ROWS,r.PASSES,r.ENGINES = old.ROWS,1,engines
    r.study(dest,cpu,dict.fromkeys(keys,old.WIDTHS[word]),files,fingerprint)


def modules(word):
    record = read(ARCHIVE/"builds.json")[word]
    files = {}
    for name in NAMES:
        key = name.removesuffix(" B")
        data = (span.HERE/word/(key+".wasm")).read_bytes()
        if identity(data)["sha256"]!=record["modules"][key]["sha256"]:
            raise ValueError("Changed rolling module")
        files[name] = dict(wasm=data,base=131072 if key in PEERS else 0,exports=w.symbols(key,{}))
    return files


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--cpu",type=int,required=True)
    cli.add_argument("--trial",choices=list(LAYOUTS))
    args = cli.parse_args()
    for name,count in LAYOUTS.items():
        if not args.trial or args.trial==name:
            print(name,count,flush=True)
            trial("i64",args.cpu,name,modules("i64"),KEYS,ENGINES,count,sources(count))
