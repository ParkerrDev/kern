"""Check recovery after a mixed burst, and the cost of an early retry."""
import argparse
from build import SRC,run
from counter_memory import identity
import cursor_variants as v
from cursor_variants import HERE,old,r,w,variants

RETRIES = {"Quick":(3,16),"Steady":(3,64),"Twice":(2,64),"Early":(2,16)}
NAMES = ("Prior","Long",*RETRIES,"C select","Long B")
KEYS = ("scattered","edges","pulse","sparse")
ENGINES = ("node","chromium")


def driver():
    old_test = "key==='scattered' && (seed>>>30)===0"
    if variants.driver().count(old_test)!=1:
        raise ValueError("Changed input fixture")
    return variants.driver().replace(old_test,"("+old_test+
        ") || (key==='pulse' && i%2048<12 && i%4===0) || (key==='sparse' && (seed>>>28)===0)")


def sources():
    path = SRC/"cursor_retry.py"
    return {**v.sources(),str(path):identity(path.read_bytes()),"retry.js":identity(driver().encode())}


def rewrite(text,width,misses,rows):
    start = text.index("local.tee 11 i32.const 3 i32.ge_u")
    stop = text.index("i32.or i32.const 1 i32.add local.tee 12",start)
    return text[:start]+f"""
    local.tee 11 i32.const {misses} i32.ge_u
    if (result i32)
      local.get 1
      local.get 11 i32.const {misses} i32.eq
      if (result i32) i32.const {rows*width-1}
      else i32.const 0 local.set 11 i32.const {1024*width-1} end
    """+text[stop:]


def build(word):
    folder = HERE/word
    wat = (folder/"Long.source.wat").read_text()
    for name,(misses,rows) in RETRIES.items():
        path = folder/(name+".source.wat")
        path.write_text(rewrite(wat,old.WIDTHS[word],misses,rows))
        run("wat2wasm",path,"-o",folder/(name+".wasm"))


def study(word,cpu):
    folder = HERE/word
    files = {}
    for name in NAMES:
        key = name.removesuffix(" B")
        path = folder/(key+".wasm")
        files[name] = dict(wasm=path.read_bytes(),base=131072 if key in w.PEERS else 0,exports=w.symbols(key,{}))
    dest = folder/"retry"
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
