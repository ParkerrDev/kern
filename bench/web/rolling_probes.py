"""Vary just the four complete rows in the grouped task loop."""
from build import run

PROBES = ("Offsets","Guard","Cold")


def probe(wat, width, variant):
    word = "i"+str(width*8)
    fn = wat[wat.index("  (func (;6;)"):wat.index("  (func (;7;)")]
    start = "      loop  ;; label = @2\n"
    step = f"        local.get 1\n        i32.const {width}\n        i32.add\n        local.set 1\n"
    inside = fn.split(start,1)[1]
    row = inside.split(step,1)[0]
    if not inside.startswith((row+step)*4) or fn.count(start)!=2:
        raise ValueError("Expected four identical rows and a scalar tail")
    def offset(i):
        return row.replace(word+".load 1",f"{word}.load 1 offset={i*width}").replace(
            word+".store 1",f"{word}.store 1 offset={i*width}")
    def advance(size):
        return f"local.get 1 i32.const {size} i32.add local.set 1\n"
    fixed = "".join(map(offset,range(4)))+advance(4*width)
    if variant=="Offsets":
        group = fixed
    else:
        checks = [f"local.get 1 {word}.load 1 offset={i*width}" for i in range(4)]
        join = f" {word}.or ".join([checks[0]+" "+checks[1],*checks[2:]])+" "+word+".or"
        if width==4:
            join += " i64.extend_i32_s"
        guard = row.split(";; label = @3\n",1)[1].split("          end\n",1)[0]+"          end\n"
        if "i64.const 65535" not in guard or fixed.count(guard)!=4:
            raise ValueError("Unexpected row guard")
        hot = fixed.replace(guard,"")
        cold = fixed if variant=="Guard" else (
            "i32.const 4 local.set 11 loop\n"+row+step+
            "local.get 11 i32.const 1 i32.sub local.tee 11 br_if 0 end\n")
        group = join+" i64.const 65535 i64.gt_u if\n"+cold+"else\n"+hot+"end\n"
    changed = fn.replace((row+step)*4,group,1)
    if variant=="Cold":
        changed = changed.replace(
            "    global.get 5","    (local i32)\n    global.get 5",1)
    return wat.replace(fn,changed)


def build(wasm,width,directory):
    wat = run("wasm2wat",wasm)
    for name in PROBES:
        path = directory/(name+".source.wat")
        path.write_text(probe(wat,width,name))
        run("wat2wasm",path,"-o",directory/(name+".wasm"))
