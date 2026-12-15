"""Keep a byte cursor across groups and vary the first mixed replacements."""
import argparse
from build import SRC,run
from counter_memory import identity
import reject_probes as p
from reject_probes import HERE,old

VARIANTS = ("Byte","Short","Loop","Inline","Twice")
NAMES = ("Prior",*VARIANTS,"C groups","Prior B")
KEYS = ("valid","edges","scattered","pulse","sparse")
ENGINES = ("node","chromium")


def sources():
    path = SRC/"reject_variants.py"
    return {**p.sources(),str(path):identity(path.read_bytes())}


def accept(word):
    width = old.WIDTHS[word]
    ext = "i64.extend_i32_s" if width==4 else ""
    wrap = "i32.wrap_i64" if width==4 else ""
    parts = []
    for i,local in enumerate((3,13,14,15)):
        delta = f"i32.const {8*i} i32.add i32.const 504 i32.and" if i else ""
        parts.append(f"""
        local.get 17 {delta} local.tee 12 local.get 12 i64.load offset=80 align=1 local.set 4
        local.get {local} {ext} local.tee 5 i64.store offset=80 align=1
        local.get 1 local.get 9 local.get 5 local.get 4 i64.sub i64.add local.tee 9
        {wrap} {word}.store 1 offset={width*i}""")
    parts.append(f"""local.get 17 i32.const 32 i32.add i32.const 504 i32.and local.set 17
        local.get 1 i32.const {4*width} i32.add local.set 1""")
    return "\n".join(parts)


def checked(word,inline):
    width = old.WIDTHS[word]
    ext = "i64.extend_i32_s" if width==4 else ""
    wrap = "i32.wrap_i64" if width==4 else ""
    out = []
    if not inline:
        out.append(f"""local.get 1 i32.const {4*width} i32.add local.set 12
            loop local.get 1 {word}.load 1 local.set 3""")
    for i,local in enumerate((3,13,14,15) if inline else (3,)):
        out.append(f"""
        local.get 1 local.get {local} {ext} i64.const 65535 i64.gt_u
        if (result {word}) {word}.const -1
        else
          local.get 17 local.get 17 i64.load offset=80 align=1 local.set 4
          local.get {local} {ext} local.tee 5 i64.store offset=80 align=1
          local.get 17 i32.const 8 i32.add i32.const 504 i32.and local.set 17
          local.get 9 local.get 5 local.get 4 i64.sub i64.add local.tee 9 {wrap}
        end {word}.store 1 offset={width*i}""")
    if inline:
        out.append(f"local.get 1 i32.const {4*width} i32.add local.set 1")
    else:
        out.append(f"local.get 1 i32.const {width} i32.add local.tee 1 local.get 12 i32.lt_u br_if 0 end")
    return "\n".join(out)


def rewrite(text,word,name):
    width = old.WIDTHS[word]
    start = text.index("      loop  ;; label = @2\n",text.index("  (func (;6;)"))
    body = text.index("            local.get 11\n",start)
    scale = text.index("            local.get 8\n            i32.wrap_i64",body)
    loop = text.index("            loop  ;; label = @5\n",scale)
    unscale = text.index("            local.get 17\n            i32.const 3\n            i32.shr_u",loop)
    end = text.index("          end\n        else\n          i32.const 0",unscale)
    fast = text.index("          local.get 8\n",end)
    bottom = text.index("        end\n        local.get 1\n        local.get 2",fast)
    tail = text.index("    end\n    local.get 1\n    local.get 0\n",bottom)
    conditional = text[loop:unscale]
    if name=="Byte":
        mixed = text[body:scale]+conditional
    else:
        threshold = 2 if name=="Twice" else 3
        check = f"local.get 11 i32.const 1 i32.add local.tee 11 i32.const {threshold} i32.ge_u"
        long_run = f"""
          i32.const 0 local.set 11
          local.get 1 i32.const {width*1024-1} i32.or i32.const 1 i32.add local.tee 12
          local.get 2 local.get 12 local.get 2 i32.lt_u select"""
        if name=="Short":
            mixed = check+f""" if (result i32) {long_run}
              else local.get 1 i32.const {width*4} i32.add end local.set 12
            """+conditional
        else:
            mixed = check+f""" if {long_run} local.set 12
              {conditional} else {checked(word,name=="Inline")} end
            """
    return (text[:start]+text[scale:loop]+text[start:body]+mixed+text[end:fast]+
            accept(word)+"\n"+text[bottom:tail]+text[unscale:end]+text[tail:])


def build(word):
    folder = HERE/word
    source = "Eight" if word=="i32" else "Run"
    wat = (folder/(source+".source.wat")).read_text()
    for name in VARIANTS:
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
            p.study(word,args.cpu,"variants",NAMES,KEYS,ENGINES,sources())
