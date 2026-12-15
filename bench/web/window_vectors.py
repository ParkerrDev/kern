"""Keep both memories in place and vectorize writes after a proven rejection."""
import argparse
from build import SRC,run
from counter_memory import identity
from window_order import HERE,old,w,trial,sources as previous
from window_span_probes import replace

NAMES = ("Slop","Stores","Pair","Block")
ENGINES = ("node","webkit")
KEYS = ("short","intervals","irregular","invalid","above","drift","valid")


def sources():
    path = SRC/"window_vectors.py"
    return {**previous(0),str(path):identity(path.read_bytes())}


def stores(word,size):
    splat = "i32x4" if word=="i32" else "i64x2"
    return "".join(f"local.get 1 {word}.const -1 {splat}.splat v128.store 1 offset={i}\n"
                   for i in range(size-16,-1,-16))+f"local.get 1 i32.const {size} i32.add local.set 1\n"


def local(text):
    head,body = text.split("  (func (;6;)")
    return head+"  (func (;6;)"+body.replace(")\n    global.get 5", " v128)\n    global.get 5",1)


def lookahead(word,size):
    step = f"block loop local.get 1 i32.const {size} i32.add local.get 2 i32.gt_u br_if 1\n"
    for i in range(0,size,16):
        step += f"local.get 1 v128.load 1 offset={i}"+(" v128.and" if i else "")+"\n"
    step += "local.tee 18 i64x2.extract_lane 0 local.get 18 i64x2.extract_lane 1 i64.and\n"
    if word=="i32":
        step += "local.tee 4 local.get 4 i64.const 32 i64.shr_u i64.and i32.wrap_i64 i64.extend_i32_s\n"
    step += "i64.const 65535 i64.gt_u i32.eqz br_if 1\n"
    return step+stores(word,size)+"br 0 end end\n"


def change(text,word,name):
    group = 4*old.WIDTHS[word]
    start = text.index("          if  ;; label = @4\n",text.index("  (func (;6;)"))+len("          if  ;; label = @4\n")
    finish = text.index("          else\n",start)
    original = text[start:finish]
    if original.count("i64.store 1")!=4+group//8:
        raise ValueError("Different rejection path")
    if name=="Stores":
        test = original[original.index("            block"):original.rindex("                br_if 1 (;@5;)")]
        step = test+"br_if 1\n"+stores(word,32)+"br 0 end end\n"
    else:
        step = lookahead(word,32 if name=="Pair" else 128)
    result = text[:start]+stores(word,group)+step+text[finish:]
    return result if name=="Stores" else local(result)


def build(word):
    folder = HERE/word
    text = run("wasm2wat",folder/"Slop.wasm")
    for name in NAMES[1:]:
        p = folder/(name+".source.wat")
        p.write_text(change(text,word,name))
        run("wat2wasm",p,"-o",folder/(name+".wasm"))


def study(word,cpu,tag,names,keys,fingerprint,engines=ENGINES):
    files = {n:dict(wasm=(HERE/word/(n+".wasm")).read_bytes(),base=0,exports=w.symbols(n,{}))
             for n in names}
    trial(word,cpu,tag,files,keys,engines,0,fingerprint)


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--cpu",type=int)
    args = cli.parse_args()
    for word in old.WIDTHS:
        build(word)
        if args.cpu is not None:
            study(word,args.cpu,"vectors",NAMES,KEYS,sources())
