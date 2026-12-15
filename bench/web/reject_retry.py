"""Try checked mixed groups with a short retry before the sustained loop."""
import argparse
from build import SRC,run
from counter_memory import identity
import reject_variants as v
from reject_variants import HERE,old,p

RETRIES = ("First","Staged","Third","Later")
NAMES = ("Prior","Byte",*RETRIES,"C groups","Byte B")
KEYS = ("edges","scattered","pulse","sparse")
ENGINES = ("node","webkit")


def sources():
    path = SRC/"reject_retry.py"
    return {**v.sources(),str(path):identity(path.read_bytes())}


def rewrite(text,word,name):
    width = old.WIDTHS[word]
    start = text.index("            local.tee 11\n")
    loop = text.index("            loop  ;; label = @5\n",start)
    stop = text.index("          end\n        else\n          i32.const 0",loop)
    counter = 3 if name in ("Third","Later") else 2
    limit = text[start:loop].replace("i32.const 2\n",f"i32.const {counter}\n")
    mixed = text[loop:stop]
    if name=="First":
        cutoff = 2
    elif name=="Staged":
        cutoff = 3
    elif name=="Third":
        cutoff = 3
    else:
        return text[:start]+limit+text[loop:]
    limit = limit.replace("i32.const 0\n                local.set 11","")
    reset = f"local.get 11 i32.const {counter+1} i32.eq if i32.const 0 local.set 11 end"
    checked = v.checked(word,False).split("local.set 12",1)[1]
    return text[:start]+limit+f"""
    local.get 11 i32.const {cutoff} i32.ge_u if {reset}
      {mixed}
    else {checked} end
    """+text[stop:]


def build(word):
    folder = HERE/word
    wat = (folder/"Byte.source.wat").read_text()
    for name in RETRIES:
        path = folder/(name+".source.wat")
        path.write_text(rewrite(wat,word,name))
        run("wat2wasm",path,"-o",folder/(name+".wasm"))


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--cpu",type=int)
    args = cli.parse_args()
    for word in old.WIDTHS:
        build(word)
        if args.cpu is not None:
            p.study(word,args.cpu,"retry",NAMES,KEYS,ENGINES,sources())
