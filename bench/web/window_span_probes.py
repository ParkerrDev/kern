"""Compare different span lengths when four-reading checks are inconclusive."""
import argparse
from build import OUT,SRC
from counter_memory import identity
import transition_runs as prev
from transition_runs import old,r,w

BASE = "1500da46b43e51952c128026ec7e3df85bdffa2e"
HERE = OUT/"window-spans"
PROBES = ("First","Twice","Nearby","Stretch")
NAMES = ("Prior",*PROBES,"C tagged","Zig","Prior B")
KEYS = ("irregular","scattered","sparse","pulse","short","intervals")
ENGINES = ("node","chromium")


def sources():
    path = SRC/"window_span_probes.py"
    return {**prev.sources(),str(path):identity(path.read_bytes())}


def replace(text,old,new):
    if text.count(old)!=1:
        raise ValueError("Changed span calculation")
    return text.replace(old,new)


def limits(text):
    start = text.index("            local.get 11\n",text.index("  (func (;6;)"))
    end = text.index("            local.tee 12\n            local.get 2\n",start)
    return text[:start],text[start:end],text[end:]


def rewrite(text,word,name):
    width = old.WIDTHS[word]
    head,middle,tail = limits(text)
    long = f"local.get 1 i32.const {1024*width-1} i32.or i32.const 1 i32.add"
    if name=="First":
        middle = long
    elif name=="Twice":
        middle = f"""
            local.get 11 local.get 1 i32.const 1 i32.add i32.eq if (result i32)
              {long}
            else
              local.get 1 i32.const {4*width} i32.add local.tee 12
              i32.const 1 i32.add local.set 11 local.get 12
            end"""
    elif name=="Nearby":
        # Retain the second tag for up to 32 more rows. An older first
        # tag cannot pass the comparison with the current position plus two.
        middle = replace(middle,"i32.const 2\n              i32.add\n              local.set 11",
                         f"i32.const {32*width+2} i32.add local.set 11")
        middle = replace(middle,"i32.eq\n              if","i32.ge_u\n              if")
    elif name=="Stretch":
        middle = replace(middle,f"i32.const {1024*width-1}\n",f"i32.const {8192*width-1}\n")
    else:
        raise ValueError(name)
    return head+middle+"\n"+tail


def build(word):
    folder = HERE/word
    folder.mkdir(exist_ok=True,parents=True)
    old.library(HERE/BASE[:7],word,folder/"Prior.wasm")
    prev.p.emit(folder,word,PROBES,rewrite)
    for name in prev.PEERS:
        file = name+".wasm"
        (folder/file).write_bytes((prev.HERE/word/file).read_bytes())


def study(word,cpu,tag,names,keys,engines,fingerprint):
    folder = HERE/word
    files = {}
    for name in names:
        key = name.removesuffix(" B")
        path = folder/(key+".wasm")
        files[name] = dict(wasm=path.read_bytes(),base=131072 if key in prev.PEERS else 0,
                           exports=w.symbols(key,{}))
    dest = folder/tag
    dest.mkdir()
    r.harness = prev.driver
    r.ROWS,r.PASSES,r.ENGINES = old.ROWS,1,engines
    r.study(dest,cpu,dict.fromkeys(keys,old.WIDTHS[word]),files,fingerprint)


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--cpu",type=int)
    args = cli.parse_args()
    for word in old.WIDTHS:
        build(word)
        if args.cpu is not None:
            study(word,args.cpu,"probes",NAMES,KEYS,ENGINES,sources())
