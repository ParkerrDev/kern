"""Measure recovery after a burst and the case of a full rejected group."""
import argparse
from build import SRC,run
from counter_memory import identity
import pair_runs as r
import rolling_runs as old
import window_probes as p

VARIANTS = ("Sticky","Retry","Fill","Burst")
NAMES = ("Prior",*VARIANTS,"C","Prior B","Fill B")
KEYS = ("edges","scattered","burst","invalid")
ENGINES = ("node","webkit")


def driver():
    text = (SRC/"rolling.js").read_text()
    entry = "const x = edge ?"
    if text.count(entry)!=1:
        raise ValueError("Changed fixture")
    return text.replace(entry, "const x = key==='invalid' || (key==='burst' && i<12) ? -1 : edge ?")


def sources():
    file = SRC/"window_variants.py"
    return {**p.sources(),str(file):identity(file.read_bytes()),"driver.js":identity(driver().encode())}


def rewrite(wat,word,name):
    width = old.WIDTHS[word]
    before,rest = wat.split("        if  ;; label = @3\n          local.get 2\n")
    body,after = rest.split("        else\n          i32.const 0\n          local.set 11\n",1)
    checked = body.split("          loop  ;; label = @4\n")[1].split(
        "            local.get 1\n            local.get 12\n")[0]
    if checked.count(word+".store 1\n")!=4:
        raise ValueError("Expected four checked steps")
    next4 = f"local.get 1 i32.const {4*width} i32.add"
    fallback = checked if name=="Burst" else (
        next4+" local.set 12 loop\n"+checked[:len(checked)//4]+
        "local.get 1 local.get 12 i32.lt_u br_if 0 end\n")
    mask = f"local.get 1 i32.const {256*width-1} i32.and i32.eqz br_if 1\n" if name!="Sticky" else ""
    rows = "".join(p.row(word,width,"Four",i*width).replace("local.set 13","local.set 12").replace(
        "local.get 13","local.get 12") for i in range(4))
    slow = ("local.get 11 i32.const 1 i32.add local.tee 11 i32.const 3 i32.ge_u if\n"
            "i32.const 0 local.set 11 loop\n"+rows+next4+" local.set 1\n"+mask+
            "local.get 1 local.get 2 i32.lt_u br_if 0 end\nelse\n"+fallback+"end\n")
    if name in ("Fill","Burst"):
        test = " ".join(f"local.get 1 {word}.load 1 offset={width*i}"+(" "+word+".and" if i else "")
                        for i in range(4))
        fill = "".join(f"local.get 1 {word}.const -1 {word}.store 1 offset={width*i}\n" for i in range(4))
        slow = (test+f" {word}.const 65535 {word}.gt_u if\n"+fill+next4+
                " local.set 1\nelse\n"+slow+"end\n")
    return before+"if\n"+slow+"else\ni32.const 0 local.set 11\n"+after


def build(word):
    folder = p.HERE/word
    wat = run("wasm2wat",folder/"Prior.wasm")
    for name in VARIANTS:
        path = folder/(name+".source.wat")
        path.write_text(rewrite(wat,word,name))
        run("wat2wasm",path,"-o",folder/(name+".wasm"))


def study(word,cpu):
    folder = p.HERE/word
    files = {}
    for name in NAMES:
        path = folder/(name.removesuffix(" B")+".wasm")
        files[name] = dict(wasm=path.read_bytes(),base=131072 if name=="C" else 0,exports=old.symbols(name,{}))
    dest = folder/"variants"
    dest.mkdir()
    r.harness = driver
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
