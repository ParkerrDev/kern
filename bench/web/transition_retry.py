"""Compare branch order and a shorter distribution of alternating runs."""
import argparse
from build import SRC
from counter_memory import identity
import transition_variants as v
from transition_variants import HERE,old,p

RETRIES = ("Limit","Tagged","Mixed","Early")
NAMES = ("Prior","Reset","Long",*RETRIES,"C groups")
KEYS = ("valid","intervals","short","edges","pulse","sparse")
ENGINES = ("node","chromium")


def driver():
    mark = "(key==='intervals' && i%37<19)"
    text = p.prev.driver()
    if text.count(mark)!=1:
        raise ValueError("Expected interval fixture")
    return text.replace(mark,mark+" || (key==='short' && i%21<11)")


def sources():
    path = SRC/"transition_retry.py"
    return {**v.sources(),str(path):identity(path.read_bytes()),"short.js":identity(driver().encode())}


def address(text,word,tagged):
    start = text.index("            local.get 11\n",text.index("  (func (;6;)"))
    if not tagged:
        # Local 12 is the previous limit unless a valid group reset the count.
        insert = "i32.const 0 local.get 1 local.get 12 i32.eq select"
        return text[:start]+text[start:].replace("local.get 11\n",f"local.get 11 {insert}\n",1)
    loop = text.index("            loop  ;; label = @5",start)
    valid = text.index("          i32.const 0\n          local.set 11",loop)
    width = old.WIDTHS[word]
    def span(count):
        return f"local.get 1 i32.const {count*width-1} i32.or i32.const 1 i32.add"
    # Encode the next byte position and a tag of one or two. Positions
    # only increase and each complete group advances by at least 16.
    return text[:start]+f"""
        local.get 11 local.get 1 i32.const 1 i32.add i32.eq
        if (result i32)
          {span(16)} local.tee 12 i32.const 2 i32.add local.set 11 local.get 12
        else
          local.get 11 local.get 1 i32.const 2 i32.add i32.eq
          if (result i32) {span(1024)}
          else
            local.get 1 i32.const {4*width} i32.add local.tee 12
            i32.const 1 i32.add local.set 11 local.get 12
          end
        end
        local.tee 12 local.get 2 local.get 12 local.get 2 i32.lt_u select local.set 12
    """+text[loop:valid]+text[text.index("          local.get 17",valid):]


def rewrite(text,word,name):
    if name in ("Limit","Tagged"):
        return address(text,word,name=="Tagged")
    text = p.reset(text)
    start = text.index("        if  ;; label = @3\n",text.index("  (func (;6;)"))
    inner = text.index("          if  ;; label = @4\n",start)
    failure = text.index("\n          else\n            local.get 11",inner)
    accept = text.index("\n          end\n        else\n          i32.const 0",failure)
    tail = text.index("\n        end\n        local.get 1",accept)
    upper = text[text.index("\n",start)+1:inner]
    bad = text[text.index("\n",inner)+1:failure]
    mixed = text[text.index("            local.get 11",failure):accept]
    good = text[text.index("          i32.const 0",accept):tail]
    lower = f"if {bad} else {mixed} end" if name=="Early" else f"i32.eqz if {mixed} else {bad} end"
    if name=="Mixed":
        branch = f"if {upper} {lower} else {good}"
    else:
        branch = f"i32.eqz if {good} local.get 1 local.get 2 i32.lt_u br_if 1 else {upper} {lower}"
    return text[:start]+branch+text[tail:]


def build(word):
    p.emit(HERE/word,word,RETRIES,rewrite)


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--cpu",type=int)
    args = cli.parse_args()
    for word in old.WIDTHS:
        build(word)
        if args.cpu is not None:
            p.study(word,args.cpu,"retry",NAMES,KEYS,ENGINES,sources(),driver)
