"""Use the scalar upper bound and test all lanes only on its slow path."""
import argparse
from build import SRC,run
from counter_memory import identity
import window_lanes as lanes
from window_lanes import old,w,HERE,all_high

NAMES = ("Slop","Reload","Repeat","Start")
KEYS = (*lanes.KEYS,"islands")
ENGINES = lanes.ENGINES


def sources():
    path = SRC/"window_late.py"
    return {**lanes.sources(),str(path):identity(path.read_bytes())}


def check(word):
    expression = "local.get 1 v128.load 1 "+all_high(word)
    if word=="i64":
        expression += " local.get 1 v128.load 1 offset=16 "+all_high(word)+" i32.and"
    return expression+"\n"


def change(text,word,name):
    lhs = "        if  ;; label = @3\n"
    rhs = "          if  ;; label = @4\n"
    start = text.index(lhs,text.index("  (func (;6;)"))+len(lhs)
    end = text.index(rhs,start)
    # Keep the exact lookahead for subsequent 32-byte blocks.
    tail = lanes.change(text,word,"Exact")
    cut = "          else\n            local.get 8\n"
    tail = tail[tail.index(rhs):tail.index(cut)]+text[text.index(cut):]
    test = check(word)
    if name=="Repeat":
        mark = "local.get 8 i64.const 32 i64.shr_u i32.wrap_i64 local.get 1 i32.gt_u"
        test = f"{mark} if (result i32) {test}else\n{text[start:end]}end\n"
    if name=="Start":
        test = text[start:end]
        # At the start of a mixed span, look for a rejected 32-byte prefix.
        begin = "            loop  ;; label = @5\n"
        check_end = "br_if 0 (;@5;)\n            end"
        reject = tail[tail.index("block loop"):tail.index(cut)]
        reject = reject.replace("local.get 2 i32.gt_u","local.get 12 i32.gt_u")
        tail = lanes.span.p.replace(tail,begin,reject+"local.get 1 local.get 12 i32.lt_u if\n"+begin)
        tail = lanes.span.p.replace(tail,check_end,check_end+" end")
    return text[:start]+test+tail


def build(word):
    folder = HERE/word
    text = run("wasm2wat",folder/"Slop.wasm")
    for name in NAMES[1:]:
        p = folder/(name+".source.wat")
        p.write_text(change(text,word,name))
        run("wat2wasm",p,"-o",folder/(name+".wasm"))


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--cpu",type=int)
    args = cli.parse_args()
    for word in old.WIDTHS:
        build(word)
        if args.cpu is not None:
            files = {n:dict(wasm=(HERE/word/(n+".wasm")).read_bytes(),base=0,exports=w.symbols(n,{}))
                     for n in NAMES}
            lanes.study(word,args.cpu,"late",files,KEYS,ENGINES,sources())
