"""Test reversed memory indices and two ways of reusing a mixed group's inputs."""
import argparse
import re
from build import SRC,run
from counter_memory import identity
from window_order import HERE,old,span,w,modules,trial,sources as previous

NAMES = ("Slop","Swap","Carry","Split")
ENGINES = ("node","webkit")
KEYS = ("short","irregular","scattered","drift","valid")
replace = span.p.replace


def sources():
    path = SRC/"window_reuse.py"
    return {**previous(0),str(path):identity(path.read_bytes())}


def swap(text):
    memory = "  (memory (;0;) 1 1)\n  (memory (;1;) 1 32767)"
    text = replace(text,memory,"  (memory (;0;) 1 32767)\n  (memory (;1;) 1 1)")
    text = replace(text,'(export "memory" (memory 1))','(export "memory" (memory 0))')
    if text.count("memory.size 1")!=3 or "(data " in text:
        raise ValueError("Different rolling memory declarations")
    text = text.replace("memory.size 1","memory.size")
    def change(m):
        return m[1]+("" if m[2] else " 1")
    return re.sub(r"(i(?:32|64)\.(?:load|store))( 1)?(?=[ \n])",change,text)


def reuse(text,word,split):
    width = old.WIDTHS[word]
    prefix,loop = text.split("            loop  ;; label = @5\n")
    prefix += "            "
    body,after = loop.split("              local.tee 1\n              local.get 12\n")
    tail = "              i32.lt_u\n              br_if 0 (;@5;)\n            end"
    if not after.startswith(tail):
        raise ValueError("Changed mixed loop")
    saved,refill = body,[]
    for i,lane in enumerate((3,13,14,15)):
        off = f" offset={i*width}" if i else ""
        load = f"local.get 1\n              {word}.load 1{off}"
        saved = replace(saved,load+"\n              local.tee 3",f"local.get {lane}")
        if i:
            start = saved.index(f"local.get {lane}\n")
            saved = saved[:start]+saved[start:].replace("local.get 3\n",f"local.get {lane}\n",1)
        refill.append(load+f" local.set {lane}")
    step = "local.tee 1 local.get 12 i32.ge_u"
    if split:
        suffix = replace(loop,tail,tail+" end")
        return prefix+f"block\n{saved}{step} br_if 0 loop\n{suffix}"
    next_group = "\n".join(refill)
    code = f"block loop\n{saved}{step} br_if 1\n{next_group}\nbr 0 end end"
    return prefix+code+after[len(tail):]


def build(word):
    folder = HERE/word
    folder.mkdir(parents=True,exist_ok=True)
    path = folder/"Slop.wasm"
    path.write_bytes(modules(word)["Slop"]["wasm"])
    text = run("wasm2wat",path)
    for name in NAMES[1:]:
        wat = folder/(name+".source.wat")
        wasm = folder/(name+".wasm")
        source = swap(text) if name=="Swap" else reuse(text,word,name=="Split")
        wat.write_text(source)
        run("wat2wasm",wat,"-o",wasm)
        run("wasm-validate",wasm)


def study(word,cpu):
    files = {n:dict(wasm=(HERE/word/(n+".wasm")).read_bytes(),base=0,exports=w.symbols(n,{}))
             for n in NAMES}
    trial(word,cpu,"reuse",files,KEYS,ENGINES,0,sources())


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--cpu",type=int)
    args = cli.parse_args()
    for word in old.WIDTHS:
        build(word)
        if args.cpu is not None:
            study(word,args.cpu)
