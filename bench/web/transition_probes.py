"""Measure what to do at transitions between valid and rejected groups."""
import argparse
from build import OUT,SRC,run
from counter_memory import identity
import reject_runs as prev
from reject_runs import old,r,v,w

BASE = "f9a723f830f79bb86b01aa2f4408a4f5b8ca0984"
HERE = OUT/"transitions"
PROBES = ("Reset","Branch","Inline","Narrow")
NAMES = ("Prior",*PROBES,"C groups","Zig","Prior B")
KEYS = ("intervals","edges","pulse","sparse","scattered")
ENGINES = ("node","chromium")


def sources():
    path = SRC/"transition_probes.py"
    return {**prev.sources(),str(path):identity(path.read_bytes())}


def reset(text):
    at = text.index("          if  ;; label = @4\n",text.index("  (func (;6;)"))
    body = text.index("\n",at)+1
    return text[:body]+"            i32.const 0\n            local.set 11\n"+text[body:]


def rewrite(text,word,name):
    text = reset(text)
    if name=="Reset":
        return text
    start = text.index("            if (result i32)  ;; label = @5\n",text.index("            local.tee 11"))
    stop = text.index("\n            else\n",start)
    loop = text.index("            loop  ;; label = @5\n",stop)
    end = text.index("          end\n        else\n          i32.const 0",loop)
    if name=="Narrow":
        width = old.WIDTHS[word]
        return (text[:start]+text[start:stop].replace(f"i32.const {16*width-1}\n",
                f"i32.const {8*width-1}\n")+text[stop:])
    # Process only the first mixed group with four branches. The second
    # and third misses retain their original conditional spans.
    limit = text[text.index("\n",start)+1:stop]
    first = v.checked(word,name=="Inline")
    return text[:start]+f"if\n{limit} local.set 12\n{text[loop:end]} else\n{first} end\n"+text[end:]


def emit(folder,word,names,transform):
    wat = run("wasm2wat",folder/"Prior.wasm")
    for name in names:
        path = folder/(name+".source.wat")
        path.write_text(transform(wat,word,name))
        run("wat2wasm",path,"-o",folder/(name+".wasm"))


def build(word):
    folder = HERE/word
    folder.mkdir(exist_ok=True,parents=True)
    old.library(HERE/BASE[:7],word,folder/"Prior.wasm")
    emit(folder,word,PROBES,rewrite)
    for name in prev.PEERS:
        file = name+".wasm"
        (folder/file).write_bytes((prev.HERE/word/file).read_bytes())


def study(word,cpu,tag,names,keys,engines,fingerprint,driver=prev.driver):
    folder = HERE/word
    files = {}
    for name in names:
        key = name.removesuffix(" B")
        path = folder/(key+".wasm")
        files[name] = dict(wasm=path.read_bytes(),base=131072 if key in prev.PEERS else 0,
                           exports=w.symbols(key,{}))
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
