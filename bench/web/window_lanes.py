"""Compare testing the high bits of packed readings before individual updates."""
import argparse
from build import SRC,run
from counter_memory import identity
import window_vectors as v
from window_vectors import old,w,HERE,stores
from window_order import driver as base,r,span

NAMES = ("Slop","Lanes","Fold","Exact")
KEYS = (*v.KEYS,"mixedHigh","scattered")
ENGINES = v.ENGINES


def driver(count):
    text = base(count)
    return span.p.replace(text,"const x = noisy ||",
                          "const x = key==='mixedHigh' ? (i%4<2 ? -2147483648 : 65536) : noisy ||")


def sources():
    path = SRC/"window_lanes.py"
    return {**v.sources(),str(path):identity(path.read_bytes()),"high.js":identity(driver(0).encode())}


def mask(word):
    kind = "i32x4" if word=="i32" else "i64x2"
    return f"{word}.const -65536 {kind}.splat v128.and"


def all_high(word):
    return mask(word)+(" i32x4.all_true" if word=="i32" else " i64x2.all_true")


def classify(text,word,exact):
    width = old.WIDTHS[word]
    start = text.index("      loop  ;; label = @2\n",text.index("  (func (;6;)"))+len("      loop  ;; label = @2\n")
    end = text.index("          if  ;; label = @4\n",start)
    code = "local.get 1 v128.load 1 local.tee 18\n"
    if width==8:
        code += "local.get 1 v128.load 1 offset=16 local.tee 19 v128.or\n"
    code += mask(word)+" v128.any_true if local.get 18\n"
    if width==8:
        code += all_high(word)+" local.get 19 "+all_high(word)+" i32.and" if exact else (
            "local.get 19 v128.and "+all_high(word))
    else:
        code += all_high(word)
    saved = ""
    for i,slot in enumerate((3,13,14,15)):
        lanes = 16//width
        saved += f"local.get {18+i//lanes} {word}x{lanes}.extract_lane {i%lanes} local.set {slot}\n"
    text = text[:start]+code+"\n"+text[end:]
    text = span.p.replace(text,"        else\n          local.get 17\n          local.tee 12",
                          "        else\n"+saved+"          local.get 17\n          local.tee 12")
    return v.local(v.local(text)) if width==8 else v.local(text)


def change(text,word,name):
    group = 4*old.WIDTHS[word]
    mark = "          if  ;; label = @4\n"
    start = text.index(mark,text.index("  (func (;6;)"))+len(mark)
    finish = text.index("          else\n",start)
    code = stores(word,group)+"block loop local.get 1 i32.const 32 i32.add local.get 2 i32.gt_u br_if 1\n"
    code += "local.get 1 v128.load 1 "
    if name=="Exact":
        code += all_high(word)+" local.get 1 v128.load 1 offset=16 "+all_high(word)+" i32.and"
    else:
        code += "local.get 1 v128.load 1 offset=16 v128.and "+all_high(word)
    code += " i32.eqz br_if 1\n"+stores(word,32)+"br 0 end end\n"
    text = text[:start]+code+text[finish:]
    return text if name=="Lanes" else classify(text,word,name=="Exact")


def build(word):
    folder = HERE/word
    text = run("wasm2wat",folder/"Slop.wasm")
    for name in NAMES[1:]:
        p = folder/(name+".source.wat")
        p.write_text(change(text,word,name))
        run("wat2wasm",p,"-o",folder/(name+".wasm"))


def study(word,cpu,tag,files,keys,engines,fingerprint):
    dest = HERE/word/tag
    dest.mkdir()
    r.harness = lambda:driver(0)
    r.ROWS,r.PASSES,r.ENGINES = old.ROWS,1,engines
    r.study(dest,cpu,dict.fromkeys(keys,old.WIDTHS[word]),files,fingerprint)


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--cpu",type=int)
    args = cli.parse_args()
    for word in old.WIDTHS:
        build(word)
        if args.cpu is not None:
            files = {n:dict(wasm=(HERE/word/(n+".wasm")).read_bytes(),base=0,exports=w.symbols(n,{}))
                     for n in NAMES}
            study(word,args.cpu,"lanes",files,KEYS,ENGINES,sources())
