"""Explore shorter stores and longer checked runs of rejected readings."""
import argparse
from build import OUT,SRC,run
from counter_memory import identity
import cursor_runs as c
from cursor_runs import old,r,w

BASE = "f7132998f7d080f2c5d05636ebc62eaf4a0dd47c"
HERE = OUT/"rejections"
PROBES = ("Pair","Run","Eight","Fill","Sixteen")
NAMES = ("Prior",*PROBES,"C groups","Prior B")
KEYS = ("invalid","above","edges")
ENGINES = ("node","webkit")


def driver():
    text = c.retry.driver()
    mark = "const x = key==='invalid'"
    if text.count(mark)!=1:
        raise ValueError("Changed fixture")
    return text.replace(mark,"const x = key==='above' ? 65536+(seed&65535) : key==='invalid'")


def sources():
    path = SRC/"reject_probes.py"
    return {**c.sources(),str(path):identity(path.read_bytes()),"reject.js":identity(driver().encode())}


def stores(width,count):
    return "\n".join(f"local.get 1 i64.const -1 i64.store 1 offset={offset} align={width}"
                     for offset in reversed(range(0,count*width,8)))


def scan(width,count):
    # The AND of both halves of all i64 loads bounds every signed i32 lane.
    rows = [f"local.get 1 i64.load 1 offset={off} align={width}"+(" i64.and" if off else "")
            for off in range(0,width*count,8)]
    if width==4:
        rows.append("local.tee 4 local.get 4 i64.const 32 i64.shr_u i64.and i32.wrap_i64 i64.extend_i32_s")
    return "\n".join(rows)+" i64.const 65535 i64.gt_u"


def rewrite(text,word,name):
    width = old.WIDTHS[word]
    start = text.index("          if  ;; label = @4\n",text.index("  (func (;6;)"))
    stop = text.index("          else\n            local.get 11",start)
    if text[start:stop].count(word+".store 1")!=4:
        raise ValueError("Expected four rejected results")
    count = {"Pair":0,"Run":4,"Eight":8,"Fill":4,"Sixteen":16}[name]
    fill = name in ("Fill","Sixteen")
    body = "local.get 1 local.set 12" if fill else stores(width,4)
    body += f"\nlocal.get 1 i32.const {4*width} i32.add local.set 1\n"
    if count:
        body += f"""
        block loop
          local.get 1 i32.const {count*width} i32.add local.get 2 i32.gt_u br_if 1
          {scan(width,count)} i32.eqz br_if 1
          {'' if fill else stores(width,count)}
          local.get 1 i32.const {count*width} i32.add local.set 1
          br 0
        end end
        """
    if fill:
        body += "local.get 12 i32.const -1 local.get 1 local.get 12 i32.sub memory.fill 1\n"
    return text[:start]+"if\n"+body+text[stop:]


def build(word):
    folder = HERE/word
    folder.mkdir(exist_ok=True,parents=True)
    old.library(HERE/BASE[:7],word,folder/"Prior.wasm")
    wat = run("wasm2wat",folder/"Prior.wasm")
    for name in PROBES:
        path = folder/(name+".source.wat")
        path.write_text(rewrite(wat,word,name))
        run("wat2wasm",path,"-o",folder/(name+".wasm"))
    for name in c.PEERS:
        file = name+".wasm"
        (folder/file).write_bytes((c.HERE/word/file).read_bytes())


def study(word,cpu,tag,names,keys,engines,fingerprint):
    folder = HERE/word
    files = {}
    for name in names:
        key = name.removesuffix(" B")
        path = folder/(key+".wasm")
        files[name] = dict(wasm=path.read_bytes(),base=131072 if key in c.PEERS else 0,exports=w.symbols(key,{}))
    dest = folder/tag
    dest.mkdir()
    r.harness = driver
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
