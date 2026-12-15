"""Compare acceptance predicates, retry limits and parallel cursor addressing."""
import argparse

from build import OUT,SRC,run
from counter_memory import identity
import window_runs as w
from window_runs import old,r,variants

BASE = "ada4f0750f39885e08a20c10704a5b2beeb734c7"
HERE = OUT/"cursor"
PROBES = ("Direct","Span","Index","Cache","Both")
NAMES = ("Prior",*PROBES,"C select","Prior B")
KEYS = ("valid","scattered","edges")
ENGINES = ("node","webkit")


def sources():
    path = SRC/"cursor_probes.py"
    return {**w.sources(),str(path):identity(path.read_bytes())}


def loads(word):
    width = old.WIDTHS[word]
    return [f"local.get 1 {word}.load 1 offset={width*i}" for i in range(4)]


def fast(word,cache):
    width = old.WIDTHS[word]
    ext = " i64.extend_i32_s" if width==4 else ""
    wrap = " i32.wrap_i64" if width==4 else ""
    lines = []
    for i,load in enumerate(loads(word)):
        x = f"local.get {3 if i==0 else 12+i}" if cache else load
        addr = "local.get 8"+(f" i64.const {i} i64.add i64.const 63 i64.and" if i else "")
        lines.append(f"""
        {addr} i32.wrap_i64 i32.const 8 i32.mul local.tee 12
        local.get 12 i64.load offset=80 align=1 local.set 4
        {x}{ext} local.tee 5 i64.store offset=80 align=1
        local.get 1 local.get 9 local.get 5 local.get 4 i64.sub i64.add local.tee 9
        {wrap} {word}.store 1 offset={i*width}""")
    lines.append(f"""local.get 8 i64.const 4 i64.add i64.const 63 i64.and local.set 8
        local.get 1 i32.const {4*width} i32.add local.set 1""")
    return "\n".join(lines)


def span(text,width):
    # A single conditional loop covers short and sustained runs of mixed inputs.
    start = text.index("            local.get 11\n            i32.const 1")
    stop = text.index("            end\n          end\n        else",start)
    first = text.index("              loop  ;; label = @6\n",start)
    last = text.index(f"                i32.const {256*width-1}\n",first)
    chunk = text[first:last].replace("local.set 12","local.set 16").replace("local.get 12","local.get 16")
    return text[:start]+f"""
        local.get 11 i32.const 1 i32.add local.tee 11 i32.const 3 i32.ge_u
        if (result i32)
          i32.const 0 local.set 11
          local.get 1 i32.const {256*width-1} i32.or i32.const 1 i32.add local.tee 12
          local.get 2 local.get 12 local.get 2 i32.lt_u select
        else local.get 1 i32.const {4*width} i32.add end
        local.set 12
        {chunk} local.get 12 i32.lt_u br_if 0
"""+text[stop:]


def rewrite(text,word,name):
    prefix,text = text.split("  (func (;6;)",1)
    prefix += "  (func (;6;)"
    old_test = "i64.gt_u\n                i32.eqz"
    if text.count(old_test)!=4:
        raise ValueError("Conditional loop changed")
    text = text.replace(old_test,"i64.le_u")
    if name=="Direct":
        return prefix+text
    text = text.replace(" i32 i32)\n    global.get 5",f" i32 i32 {word} {word} {word} i32)\n    global.get 5",1)
    text = span(text,old.WIDTHS[word])
    if name=="Span":
        return prefix+text
    a = text.index("          local.set 11\n",text.index("        else\n          i32.const 0\n"))+len("          local.set 11\n")
    b = text.index("        end\n        local.get 1\n        local.get 2",a)
    if name=="Cache":
        body = text[a:b]
        for i in range(1,4):
            load = f"local.get 1\n          {word}.load 1 offset={i*old.WIDTHS[word]}"
            body = body.replace(load,f"local.get {12+i}")
    else:
        body = fast(word,name=="Both")
    text = text[:a]+body+"\n"+text[b:]
    if name in ("Cache","Both"):
        first = text.index("        local.get 1\n",text.index("      loop  ;; label = @2\n"))
        last = text.index("        i64.const 65535\n",first)
        group = [f"{load} local.tee {3 if i==0 else 12+i}"+(f" {word}.or" if i else "")
                 for i,load in enumerate(loads(word))]
        if word=="i32":
            group.append("i64.extend_i32_s")
        text = text[:first]+"\n".join(group)+"\n"+text[last:]
    return prefix+text


def build(word):
    folder = HERE/word
    folder.mkdir(exist_ok=True,parents=True)
    old.library(HERE/BASE[:7],word,folder/"Prior.wasm")
    wat = run("wasm2wat",folder/"Prior.wasm")
    for name in PROBES:
        path = folder/(name+".source.wat")
        path.write_text(rewrite(wat,word,name))
        run("wat2wasm",path,"-o",folder/(name+".wasm"))
    for key in w.PEERS:
        path = folder/(key+".wasm")
        path.write_bytes((w.HERE/word/path.name).read_bytes())


def study(word,cpu):
    folder = HERE/word
    files = {}
    for name in NAMES:
        key = name.removesuffix(" B")
        path = folder/(key+".wasm")
        files[name] = dict(wasm=path.read_bytes(),base=131072 if key in w.PEERS else 0,exports=w.symbols(key,{}))
    dest = folder/"probes"
    dest.mkdir()
    r.harness = variants.driver
    r.ROWS,r.PASSES,r.ENGINES = old.ROWS,1,ENGINES
    r.study(dest,cpu,dict.fromkeys(KEYS,old.WIDTHS[word]),files,sources())


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--cpu",type=int)
    args = cli.parse_args()
    for word in old.WIDTHS:
        build(word)
        if args.cpu is not None:
            study(word,args.cpu)
