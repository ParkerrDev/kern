"""Keep the two retry positions in one private local during grouped updates."""
import argparse
from build import SRC
from counter_memory import identity
import window_span_recovery as recovery
from window_span_recovery import retry,p,old,HERE,prev

PLANS = {"Packed":(256,4096,1024),"Bridge":(256,8192,2048),
         "Later":(512,8192,2048),"Capped":(256,2048,2048)}
NAMES = ("Prior","Recent",*PLANS,"Zig","Prior B")
KEYS = (*retry.KEYS,"short")
ENGINES = retry.ENGINES


def sources():
    path = SRC/"window_span_packed.py"
    return {**recovery.sources(),str(path):identity(path.read_bytes())}


def rewrite(text,word,name):
    short,long,age = PLANS[name]
    width = old.WIDTHS[word]
    head,_,tail = p.limits(text)
    # Local 8 held the original slot. Local 17 has the byte offset until
    # the loop leaves, when local 8 is replaced with the final slot.
    head = p.replace(head,"local.set 17\n      loop","local.set 17 i64.const 0 local.set 8\n      loop")

    def at(tag):
        return f"local.get 8 i32.wrap_i64 local.get 1 i32.const {tag} i32.add i32.eq"

    def save(tag):
        return f"""local.tee 12 i32.const {tag} i32.add i64.extend_i32_u
          local.get 8 i64.const -4294967296 i64.and i64.or local.set 8 local.get 12"""

    return head+f"""
        {at(1)}
        if (result i32)
          local.get 1 i32.const {width*16-1} i32.or i32.const 1 i32.add {save(2)}
        else
          {at(2)}
          if (result i32)
            local.get 1 i32.const {width*long-1} i32.const {width*short-1}
            local.get 1 local.get 8 i64.const 32 i64.shr_u i32.wrap_i64 i32.lt_u select
            i32.or i32.const 1 i32.add local.tee 12
            i32.const {width*age} i32.add i64.extend_i32_u i64.const 32 i64.shl local.set 8
            local.get 12
          else
            local.get 1 i32.const {width*4} i32.add {save(1)}
          end
        end
    """+tail


def build(word):
    prev.p.emit(HERE/word,word,PLANS,rewrite)


def study(word,cpu):
    files = {}
    for name in NAMES:
        key = name.removesuffix(" B")
        path = HERE/word/(key+".wasm")
        files[name] = dict(wasm=path.read_bytes(),base=131072 if key in prev.PEERS else 0,
                           exports=p.w.symbols(key,{}))
    dest = HERE/word/"packed"
    dest.mkdir()
    p.r.harness = retry.driver
    p.r.ROWS,p.r.PASSES,p.r.ENGINES = old.ROWS,1,ENGINES
    p.r.study(dest,cpu,dict.fromkeys(KEYS,old.WIDTHS[word]),files,sources())


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--cpu",type=int)
    args = cli.parse_args()
    for word in old.WIDTHS:
        build(word)
        if args.cpu is not None:
            study(word,args.cpu)
